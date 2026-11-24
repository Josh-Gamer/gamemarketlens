"""Owner-bound strategic commands; no implicit commit or provider activity."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
    parse_collection_run,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticCollectionInput,
    AutomaticOriginalInput,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
)
from game_market_intel.research_reports.competition_product_authority import (
    CompetitionProductAuthority,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
)
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_receipt import (
    StrategyAction,
    StrategyReceipt,
    StrategyStage,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import CollectionAction
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql import (
    automatic_candidates,
    automatic_collection,
    automatic_news_input,
    automatic_original,
)
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)
from game_market_intel.storage.postgresql.model_risk_errors import (
    risk_command,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.saved_read_authorization import (
    require_saved_read_authorization,
)
from game_market_intel.storage.postgresql.source_queue import bind_source_turn
from game_market_intel.storage.postgresql.strategy_source_snapshot import (
    capture as capture_news_sources,
)
from game_market_intel.storage.postgresql.strategy_source_snapshot import (
    competition_snapshot,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload


class PostgresqlStrategyRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def _bound(self) -> None:
        self._assert_active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def plan(self) -> StrategyPlan | None:
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        value = self._session.execute(
            text(
                "SELECT plan FROM gmi.strategy_control "
                "WHERE owner_user_id=:owner AND enabled"
            ),
            {"owner": self._owner},
        ).scalar_one_or_none()
        if value is None:
            return None
        result = StrategyPlan.model_validate_json(json.dumps(value))
        if result.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        return result

    def competition_plan(self) -> CompetitionProductAuthority | None:
        """Read only after composition admits the B product schema.

        The function exposes the caller's current revision and plan, without
        table access, grant mutation or source/model dispatch.
        """
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        value = risk_command(
            self._session,
            text("SELECT gmi.read_competition_product_authority(:owner)"),
            {"owner": self._owner},
        )
        if value == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        if value == {"outcome": "absent"}:
            return None
        result = CompetitionProductAuthority.model_validate_json(json.dumps(value))
        if result.plan.model_plan.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        return result

    def read_automatic_plan_bytes(
        self, product: ProductExecutionContext
    ) -> bytes | None:
        """Capture the immutable request plan; parse outside the transaction."""
        if product.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        value = self._session.execute(
            text("SELECT gmi.read_automatic_research_plan(:owner,:attempt)"),
            {"owner": self._owner, "attempt": product.attempt_id},
        ).scalar_one()
        if value is None:
            return None
        if type(value) is not bytes or not 1 <= len(value) <= 65536:
            raise ResearchCostUnavailable()
        return value

    def register_automatic_target(
        self, prepared: AutomaticCollectionInput, run_id: UUID
    ) -> AutomaticCollectionRun:
        if prepared.execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_collection.register_target(self._session, prepared, run_id)

    def register_automatic_original(
        self, prepared: AutomaticOriginalInput, run_id: UUID
    ) -> str:
        if prepared.execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_original.register_original(self._session, prepared, run_id)

    def read_automatic_phase(
        self,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        run_id: UUID,
    ) -> AutomaticCollectionPhase:
        if execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_candidates.read_phase(self._session, execution, target, run_id)

    def capture_strategy_phase_clock(
        self, execution: AutomaticResearchPlan
    ) -> tuple[bytes, datetime]:
        if execution.owner_user_id != self._owner or execution.version not in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        raw = risk_command(
            self._session,
            text("SELECT gmi.read_product_job_checkpoint(:owner,:attempt)"),
            {"owner": self._owner, "attempt": execution.attempt_id},
        )
        now = self._session.scalar(text("SELECT clock_timestamp()"))
        if (
            not isinstance(raw, (bytes, memoryview))
            or not 1 <= len(raw) <= 131072
            or not isinstance(now, datetime)
        ):
            raise ResearchCostUnavailable()
        return bytes(raw), now

    def site_check_command(
        self,
        attempt: UUID,
        action: str,
        binding: bytes | None = None,
        reason: str | None = None,
        receipt: bytes | None = None,
    ) -> dict[str, object]:
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        reply = self._session.scalar(
            text(
                "SELECT gmi.request_site_check("
                ":owner,:attempt,:action,:binding,:reason,:receipt)"
            ),
            dict(
                owner=self._owner,
                attempt=attempt,
                action=action,
                binding=binding,
                reason=reason,
                receipt=receipt,
            ),
        )
        if not isinstance(reply, dict):
            raise ValueError("Missing official-site checkpoint response.")
        return reply

    def capture_automatic_news_input(
        self, execution: AutomaticResearchPlan
    ) -> dict[str, object]:
        """Capture only; rederive after closing this authenticated transaction."""
        if execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_news_input.read_document(self._session, execution)

    def capture_automatic_news_phase(
        self, execution: AutomaticResearchPlan
    ) -> tuple[dict[str, object], bytes, bytes, datetime]:
        if execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_news_input.read_phase_document(self._session, execution)

    def append_automatic_phase(
        self,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        prior: AutomaticCollectionRun,
        discovery: RetainedCompetitiveProfile | None,
        *,
        now: datetime,
    ) -> AutomaticCollectionPhase:
        if execution.owner_user_id != self._owner or prior.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        return automatic_candidates.append_candidates(
            self._session, execution, target, prior, discovery, now=now
        )

    def command(
        self,
        report_id: str,
        run_id: UUID | None,
        action: StrategyAction,
        *,
        binding: str | None = None,
        plan: StrategyPlan | None = None,
        request: StrategyRequest | None = None,
        prior: UUID | None = None,
        stage: StrategyStage | None = None,
        amount: int | None = None,
        payload: bytes | None = None,
    ) -> StrategyReceipt | None:
        require_report_id(report_id)
        self._bound()
        inputs = (
            [
                {
                    "report_id": row.report_id,
                    "original_sha256": row.original_sha256,
                }
                for row in request.selections
            ]
            if request is not None
            else None
        )
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.strategy_command(:owner,:report,:run,:action,:stage,"
                ":prior,:binding,CAST(:plan AS jsonb),CAST(:inputs AS jsonb),"
                ":amount,:payload)"
            ),
            {
                "owner": self._owner,
                "report": report_id,
                "run": run_id,
                "action": action,
                "stage": stage,
                "prior": prior,
                "binding": binding,
                "plan": plan.model_dump_json() if plan else None,
                "inputs": json.dumps(inputs) if inputs is not None else None,
                "amount": amount,
                "payload": payload,
            },
        )
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        if result == {"outcome": "absent"} and action == "inspect":
            return None
        receipt = StrategyReceipt.model_validate_json(json.dumps(result))
        if (
            receipt.owner_user_id != self._owner
            or receipt.report_id != report_id
            or (run_id is not None and receipt.run_id != run_id)
            or (plan is not None and receipt.plan != plan)
            or (binding is not None and receipt.binding_sha256 != binding)
        ):
            raise ResearchCostUnavailable()
        return receipt

    def register_collection(
        self,
        report_id: str,
        run_id: UUID,
        product: ProductExecutionContext,
        *,
        original_sha256: str,
        binding: str,
        plan: CompetitionPlan,
        translation_required: bool,
    ) -> CompetitionCollectionRun:
        require_report_id(report_id)
        if (
            product.owner_user_id != self._owner
            or plan.model_plan.owner_user_id != self._owner
            or not plan.supports_collection_lifecycle
            or type(run_id) is not UUID
            or not run_id.int
            or type(translation_required) is not bool
            or any(
                len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
                for value in (original_sha256, binding)
            )
        ):
            raise ResearchCostUnavailable()
        self._bound()
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.register_competition_collection("
                ":owner,:report,:run,:attempt,:request,:original,:binding,"
                "CAST(:plan AS jsonb),:translation)"
            ),
            {
                "owner": self._owner,
                "report": report_id,
                "run": run_id,
                "attempt": product.attempt_id,
                "request": product.request_sha256,
                "original": original_sha256,
                "binding": binding,
                "plan": plan.model_dump_json(),
                "translation": translation_required,
            },
        )
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        receipt = parse_collection_run(json.dumps(result))
        if (
            receipt.owner_user_id != self._owner
            or receipt.report_id != report_id
            or receipt.run_id != run_id
            or receipt.plan != plan
            or receipt.binding_sha256 != binding
        ):
            raise ResearchCostUnavailable()
        return receipt

    def collection_command(
        self,
        report_id: str,
        run_id: UUID,
        action: CollectionAction
        | Literal["inspect", "release_unused", "fail", "expire"],
        *,
        binding: str,
        plan: CompetitionPlan,
        call: CollectionCall | None = None,
        observation: CollectionObservation | None = None,
    ) -> CompetitionCollectionRun:
        """Only an admitted source run; never reserve a model execution slot."""
        require_report_id(report_id)
        if (
            action
            not in {
                "inspect",
                "release_unused",
                "fail",
                "expire",
                "source_dispatch",
                "source_return",
                "source_settle",
                "source_release",
                "source_timeout",
                "source_failure",
            }
            or type(run_id) is not UUID
            or run_id.int == 0
            or not plan.supports_collection_lifecycle
            or plan.model_plan.owner_user_id != self._owner
            or len(binding) != 64
            or any(char not in "0123456789abcdef" for char in binding)
            or (action in {"inspect", "release_unused", "fail", "expire"})
            != (call is None)
            or (call is not None and call not in plan.calls)
            or (action == "source_return") != (observation is not None)
            or (
                action in {"source_timeout", "source_failure"}
                and (
                    call is None
                    or call.stage != "history"
                    or plan.source_charge != "explicitly-included-no-incremental-charge"
                )
            )
            or (
                observation is not None
                and call is not None
                and observation.received_bytes > call.response_bytes
            )
        ):
            raise ResearchCostUnavailable()
        self._bound()
        if action == "source_dispatch":
            bind_source_turn(self._session, self._owner)
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.competition_collection_command("
                ":owner,:report,:run,:action,:stage,"
                ":binding,CAST(:plan AS jsonb),:payload)"
            ),
            {
                "owner": self._owner,
                "report": report_id,
                "run": run_id,
                "action": action,
                "stage": call.call_id if call is not None else None,
                "binding": binding,
                "plan": plan.model_dump_json(),
                "payload": (
                    observation.model_dump_json().encode("utf-8")
                    if observation is not None
                    else None
                ),
            },
        )
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        receipt = parse_collection_run(json.dumps(result))
        if (
            receipt.owner_user_id != self._owner
            or receipt.report_id != report_id
            or receipt.run_id != run_id
            or receipt.plan != plan
            or receipt.binding_sha256 != binding
        ):
            raise ResearchCostUnavailable()
        return receipt

    def publish_collection(
        self, expected: CompetitionCollectionRun, payload: bytes
    ) -> CompetitionCollectionRun:
        """Store an externally validated bundle against an exact source receipt."""
        if (
            expected.owner_user_id != self._owner
            or not expected.plan.supports_collection_lifecycle
            or expected.state not in {"collecting", "collected"}
            or type(payload) is not bytes
            or not 1 <= len(payload) <= 1_048_576
        ):
            raise ResearchCostUnavailable()
        self._bound()
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.publish_competition_collection("
                ":owner,:report,:run,:binding,CAST(:plan AS jsonb),"
                "CAST(:receipts AS jsonb),:payload)"
            ),
            {
                "owner": self._owner,
                "report": expected.report_id,
                "run": expected.run_id,
                "binding": expected.binding_sha256,
                "plan": expected.plan.model_dump_json(),
                "receipts": json.dumps(
                    [
                        row.model_dump(mode="json")
                        for row in expected.collection_receipts
                    ]
                ),
                "payload": payload,
            },
        )
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        receipt = parse_collection_run(json.dumps(result))
        changed = {"state", "updated_at", "closed_at", "bundle_sha256"}
        if (
            receipt.state != "collected"
            or receipt.bundle_sha256 != hashlib.sha256(payload).hexdigest()
            or receipt.closed_at is None
            or receipt.closed_at < expected.updated_at
            or receipt.model_dump(exclude=changed)
            != expected.model_dump(exclude=changed)
            or (expected.state == "collected" and receipt != expected)
        ):
            raise ResearchCostUnavailable()
        return receipt

    def read_collection_bytes(
        self, report_id: str, run_id: UUID, *, shared_read: bool = False
    ) -> bytes | None:
        """Capture bounded bytes; validate their model after closing the transaction."""
        require_report_id(report_id)
        if type(run_id) is not UUID or not run_id.int:
            raise ResearchCostUnavailable()
        self._bound()
        authorize = (
            require_saved_read_authorization
            if shared_read
            else require_transaction_authorization
        )
        authorize(self._session, self._owner)
        value = self._session.execute(
            text("SELECT gmi.read_competition_collection(:owner,:report,:run)"),
            {"owner": self._owner, "report": report_id, "run": run_id},
        ).scalar_one()
        if value is None:
            return None
        if type(value) is not bytes or not 1 <= len(value) <= 1_048_576:
            raise ResearchCostUnavailable()
        return value

    def capture_commercial_sources(
        self,
        report_id: str,
        context: ProductExecutionContext,
        execution_sha256: str,
    ) -> StoredCommercialStrategySnapshot:
        """Capture sealed bytes under current ownership; parse after SQL close."""
        require_report_id(report_id)
        if context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        rows = self._session.execute(
            text(
                "SELECT phase,content FROM gmi.read_saved_gamalytic_phases("
                ":owner,:report,:attempt,:execution)"
            ),
            dict(
                owner=self._owner,
                report=report_id,
                attempt=context.attempt_id,
                execution=execution_sha256,
            ),
        ).all()
        return StoredCommercialStrategySnapshot.capture(
            context, execution_sha256, tuple((row[0], row[1]) for row in rows)
        )

    def read_product_snapshot(
        self, report_id: str, run_id: UUID | None = None, *, shared_read: bool = False
    ) -> (
        tuple[
            StoredStrategyPayload
            | StoredCompetitionSnapshot
            | StoredNewsStrategySnapshot,
            StrategyReceipt,
        ]
        | None
    ):
        """Capture only applicable journals; historical A/B needs no C tables."""
        selected = self.read_snapshot(report_id, run_id, shared_read=shared_read)
        if selected is None:
            return None
        payload, model = selected
        lookup = payload.news
        if lookup is not None and lookup.context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        if lookup is not None:
            return (
                capture_news_sources(
                    self._session,
                    self._owner,
                    self._assert_active,
                    report_id,
                    payload,
                    shared_read=shared_read,
                ),
                model,
            )
        collection = (
            self._read_competition_snapshot(report_id, payload, shared_read=shared_read)
            if payload.competition
            else None
        )
        return (collection if collection is not None else payload), model

    def _read_competition_snapshot(
        self, report_id: str, payload: StoredStrategyPayload, *, shared_read: bool
    ) -> StoredCompetitionSnapshot:
        raw = self.read_collection_bytes(
            report_id, payload.selected, shared_read=shared_read
        )
        value = self._session.execute(
            text("SELECT gmi.read_competition_publication(:owner,:report,:run)"),
            {"owner": self._owner, "report": report_id, "run": payload.selected},
        ).scalar_one()
        return competition_snapshot(self._owner, report_id, payload, raw, value)

    def read(
        self, report_id: str, run_id: UUID | None = None
    ) -> tuple[SavedStrategy | SavedSemanticResearch, StrategyReceipt] | None:
        """Versioned A read; product callers use the explicit union capture."""
        captured = self.read_snapshot(report_id, run_id)
        if captured is None:
            return None
        payload, receipt = captured
        return payload.validate(report_id, receipt), receipt

    def read_snapshot(
        self, report_id: str, run_id: UUID | None = None, *, shared_read: bool = False
    ) -> tuple[StoredStrategyPayload, StrategyReceipt] | None:
        require_report_id(report_id)
        self._bound()
        authorize = (
            require_saved_read_authorization
            if shared_read
            else require_transaction_authorization
        )
        authorize(self._session, self._owner)
        payload = self._session.execute(
            text("SELECT gmi.read_strategy(:owner,:report,:run)"),
            {"owner": self._owner, "report": report_id, "run": run_id},
        ).scalar_one()
        if payload is None:
            return None
        captured = StoredStrategyPayload.capture(payload)
        if run_id is not None and captured.selected != run_id:
            raise ResearchCostUnavailable()
        receipt = self.command(report_id, captured.selected, "inspect")
        if receipt is None:
            raise ResearchCostUnavailable()
        return captured, receipt
