"""Transactional C projection persistence; no collection, model call or commit."""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.sources.steam_news import SteamNewsSnapshot
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.news_collection import (
    PostgresqlNewsCollectionRepository,
)


class PostgresqlNewsProjectionRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def publish(
        self, expected: NewsCollectionRun, index: int, snapshot: SteamNewsSnapshot
    ) -> NewsCollectionRun:
        expected = NewsCollectionRun.model_validate_json(expected.model_dump_json())
        snapshot = SteamNewsSnapshot.model_validate_json(snapshot.model_dump_json())
        if (
            expected.owner_user_id != self._owner
            or type(index) is not int
            or expected.binding.plan is None
            or not 0 <= index < len(expected.binding.plan.sources)
            or expected.state != "collecting"
        ):
            raise ResearchCostUnavailable()
        source = expected.binding.plan.sources[index]
        retained = RetainedNewsProjection.capture(
            source, snapshot, now=max(expected.updated_at, snapshot.retrieved_at)
        )
        prior = expected.collection_receipts[index]
        # Publication retries may read their exact prior result, never recollect.
        if prior.outcome is not None:
            if (
                not isinstance(prior.outcome, NewsProjectionOutcome)
                or prior.outcome.snapshot_sha256 != retained.snapshot_sha256
            ):
                raise ResearchCostUnavailable()
        else:
            retained.classify(
                prior, source, now=max(expected.updated_at, snapshot.retrieved_at)
            )
        self._active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.publish_news_projection("
                ":owner,:run,:binding,:revision,:index,:payload)"
            ),
            dict(
                owner=self._owner,
                run=expected.run_id,
                binding=expected.binding_sha256,
                revision=expected.revision,
                index=index,
                payload=canonical(snapshot),
            ),
        )
        result = NewsCollectionRun.model_validate_json(json.dumps(raw))
        if prior.outcome is not None:
            if result != expected:
                raise ResearchCostUnavailable()
            return result
        rows = list(expected.collection_receipts)
        rows[index] = retained.classify(prior, source, now=result.updated_at)
        compare = NewsCollectionRun.model_validate(
            {
                **expected.model_dump(),
                "collection_receipts": tuple(rows),
                "revision": expected.revision + 1,
                "updated_at": result.updated_at,
            }
        )
        if result != compare:
            raise ResearchCostUnavailable()
        return result

    def read(self, report: str, run: UUID, index: int) -> RetainedNewsProjection:
        journal = PostgresqlNewsCollectionRepository(
            self._session, self._owner, self._active
        ).read(report, run)
        return self._read_projection(journal, index)

    def capture_known(
        self, expected: NewsCollectionRun
    ) -> tuple[RetainedNewsProjection, ...]:
        """Capture a complete known inventory, without recollection or new work.

        This read is not publication authority. The final owner must compare
        these immutable seals under its own transaction before changing stages.
        Ordinary failures have no projection; missing successful bytes fail.
        """
        expected = NewsCollectionRun.model_validate_json(expected.model_dump_json())
        if expected.owner_user_id != self._owner or expected.state != "known":
            raise ResearchCostUnavailable()
        journals = PostgresqlNewsCollectionRepository(
            self._session, self._owner, self._active
        )
        if journals.read(expected.report_id, expected.run_id) != expected:
            raise ResearchCostUnavailable()
        result = tuple(
            self._read_projection(expected, index)
            for index, receipt in enumerate(expected.collection_receipts)
            if isinstance(receipt.outcome, NewsProjectionOutcome)
        )
        if journals.read(expected.report_id, expected.run_id) != expected:
            raise ResearchCostUnavailable()
        return result

    def _read_projection(
        self, journal: NewsCollectionRun, index: int
    ) -> RetainedNewsProjection:
        if (
            type(index) is not int
            or journal.binding.plan is None
            or not 0 <= index < len(journal.binding.plan.sources)
        ):
            raise ResearchCostUnavailable()
        raw = risk_command(
            self._session,
            text("SELECT gmi.read_news_projection(:owner,:report,:run,:index)"),
            dict(
                owner=self._owner,
                report=journal.report_id,
                run=journal.run_id,
                index=index,
            ),
        )
        if not isinstance(raw, (bytes, memoryview)) or not 0 < len(raw) <= 524288:
            raise ResearchCostUnavailable()
        result = RetainedNewsProjection.model_validate_json(bytes(raw))
        source = journal.binding.plan.sources[index]
        receipt = journal.collection_receipts[index]
        if (
            result.request != source.request
            or result.source_sha256 != receipt.source_sha256
            or not isinstance(receipt.outcome, NewsProjectionOutcome)
            or receipt.outcome.snapshot_sha256 != result.snapshot_sha256
            or receipt.outcome.permitted_items
            != (len(result.items) if source.permission.model_text else 0)
            or any(row.feed_name not in source.feed_names for row in result.items)
        ):
            raise ResearchCostUnavailable()
        prior = NewsCollectionReceipt.model_validate(
            {**receipt.model_dump(), "outcome": None}
        )
        if result.classify(prior, source, now=receipt.updated_at) != receipt:
            raise ResearchCostUnavailable()
        return result
