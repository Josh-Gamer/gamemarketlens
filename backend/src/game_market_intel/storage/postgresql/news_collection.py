"""Owner-bound C source commands; no commit, provider call or publication."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsQueueOmission,
    OrdinaryNewsFailure,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.sources.steam_news import NEWS_BYTES
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.source_queue import bind_source_turn

type NewsCollectionAction = Literal[
    "dispatch",
    "return",
    "settle",
    "ordinary_failure",
    "transport_failure",
    "queue_release",
    "close",
    "fail",
]


class PostgresqlNewsCollectionRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def _bound(self) -> None:
        self._active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def register(
        self,
        context: ProductExecutionContext,
        run_id: UUID,
        binding: AutomaticNewsBinding,
    ) -> NewsCollectionRun:
        """Requires the SQL binding owner; Python validation grants nothing."""
        binding = AutomaticNewsBinding.model_validate_json(binding.model_dump_json())
        if (
            context.owner_user_id != self._owner
            or type(run_id) is not UUID
            or not run_id.int
            or (binding.plan is not None and binding.plan.context != context)
        ):
            raise ResearchCostUnavailable()
        self._bound()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.register_news_collection("
                ":owner,:attempt,:run,:binding,:sources)"
            ),
            {
                "owner": self._owner,
                "attempt": context.attempt_id,
                "run": run_id,
                "binding": canonical(binding),
                "sources": [canonical(source) for source in binding.plan.sources]
                if binding.plan is not None
                else [],
            },
        )
        result = NewsCollectionRun.model_validate_json(json.dumps(raw))
        if (
            result.owner_user_id != self._owner
            or result.attempt_id != context.attempt_id
            or result.request_sha256 != context.request_sha256
            or result.run_id != run_id
            or result.binding != binding
        ):
            raise ResearchCostUnavailable()
        return result

    def read(self, report_id: str, run_id: UUID) -> NewsCollectionRun:
        require_report_id(report_id)
        if type(run_id) is not UUID or not run_id.int:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        raw = risk_command(
            self._session,
            text("SELECT gmi.read_news_collection(:owner,:report,:run)"),
            {"owner": self._owner, "report": report_id, "run": run_id},
        )
        result = NewsCollectionRun.model_validate_json(json.dumps(raw))
        if (
            result.owner_user_id != self._owner
            or result.report_id != report_id
            or result.run_id != run_id
        ):
            raise ResearchCostUnavailable()
        return result

    def command(
        self,
        expected: NewsCollectionRun,
        action: NewsCollectionAction,
        *,
        source_index: int | None = None,
        observation: CollectionObservation | None = None,
        reason: OrdinaryNewsFailure | NewsQueueOmission | None = None,
    ) -> NewsCollectionRun:
        expected = NewsCollectionRun.model_validate_json(expected.model_dump_json())
        if (
            expected.owner_user_id != self._owner
            or action
            not in {
                "dispatch",
                "return",
                "settle",
                "ordinary_failure",
                "transport_failure",
                "queue_release",
                "close",
                "fail",
            }
            or (action in {"close", "fail"}) != (source_index is None)
            or (
                source_index is not None
                and (
                    type(source_index) is not int
                    or not 0 <= source_index < len(expected.collection_receipts)
                )
            )
            or (action == "return") != (observation is not None)
            or (observation is not None and observation.received_bytes > NEWS_BYTES)
            or (action in {"ordinary_failure", "transport_failure", "queue_release"})
            != (reason is not None)
        ):
            raise ResearchCostUnavailable()
        # Validate closed reason/transition semantics before any SQL call. This
        # check is not a dispatch permit: SQL independently owns the current CAS.
        prior = (
            expected.collection_receipts[source_index]
            if source_index is not None
            else None
        )
        if prior is not None:
            self._advance(prior, action, expected.updated_at, observation, reason)
        self._bound()
        if action == "dispatch":
            bind_source_turn(self._session, self._owner)
        payload = (
            observation.model_dump_json().encode("utf-8")
            if observation is not None
            else json.dumps({"reason": reason}).encode("utf-8")
            if reason is not None
            else None
        )
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.news_collection_command("
                ":owner,:run,:binding,:revision,:action,:index,:payload)"
            ),
            {
                "owner": self._owner,
                "run": expected.run_id,
                "binding": expected.binding_sha256,
                "revision": expected.revision,
                "action": action,
                "index": source_index,
                "payload": payload,
            },
        )
        result = NewsCollectionRun.model_validate_json(json.dumps(raw))
        excluded = {
            "collection_receipts",
            "state",
            "revision",
            "updated_at",
            "closed_at",
        }
        rows = list(expected.collection_receipts)
        if source_index is not None and prior is not None:
            rows[source_index] = self._advance(
                prior, action, result.updated_at, observation, reason
            )
        unresolved = any(row.state in {"dispatched", "returned"} for row in rows)
        state = (
            "known"
            if action == "close"
            else "uncertain"
            if action == "fail" and unresolved
            else "failed"
            if action == "fail" or (expected.state == "uncertain" and not unresolved)
            else expected.state
        )
        if (
            result.model_dump(exclude=excluded) != expected.model_dump(exclude=excluded)
            or result.revision != expected.revision + 1
            or result.updated_at < expected.updated_at
            or result.collection_receipts != tuple(rows)
            or result.state != state
            or result.closed_at
            != (
                result.updated_at if action in {"close", "fail"} else expected.closed_at
            )
        ):
            raise ResearchCostUnavailable()
        return result

    @staticmethod
    def _advance(
        prior: NewsCollectionReceipt,
        action: NewsCollectionAction,
        now: datetime,
        observation: CollectionObservation | None,
        reason: OrdinaryNewsFailure | NewsQueueOmission | None,
    ) -> NewsCollectionReceipt:
        if action == "dispatch":
            return prior.advance("dispatched", now)
        if action == "return":
            return prior.advance("returned", now, observation=observation)
        if action == "settle":
            return prior.advance("settled", now)
        if action == "transport_failure" and (
            reason == "news_timeout" or reason == "news_upstream"
        ):
            return prior.transport_failed(reason, now)
        if action == "queue_release" and (
            reason == "source_queue_busy" or reason == "source_wait_expired"
        ):
            return prior.release(reason, now)
        if action == "ordinary_failure" and (
            reason == "news_timeout"
            or reason == "news_rate_limited"
            or reason == "news_unavailable"
            or reason == "news_upstream"
            or reason == "news_response_invalid"
        ):
            return prior.fail(reason, now)
        raise ResearchCostUnavailable()
