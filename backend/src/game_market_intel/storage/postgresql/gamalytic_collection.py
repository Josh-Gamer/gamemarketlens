"""Typed commercial journal commands; caller owns short transaction and commit."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.product_job_checkpoint import ProductPhaseClock
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticCollectionReceipt,
    GamalyticOrdinaryFailure,
    GamalyticQueueOmission,
    GamalyticTransportFailure,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.automatic_gamalytic_input import (
    read_phase_document,
)
from game_market_intel.storage.postgresql.automatic_gamalytic_target import (
    reserve_target,
)
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.source_queue import bind_source_turn

type GamalyticAction = Literal[
    "dispatch", "observe", "publish", "fail", "transport_failed", "release"
]
type GamalyticReason = (
    GamalyticOrdinaryFailure | GamalyticQueueOmission | GamalyticTransportFailure
)
_KEYS = {"version", "binding", "revision", "receipt", "allowance", "snapshot"}


class PostgresqlGamalyticCollectionRepository:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def _checked(
        self, expected: GamalyticCollectionRecord
    ) -> GamalyticCollectionRecord:
        self._active()
        try:
            checked = GamalyticCollectionRecord.model_validate_json(canonical(expected))
            if checked.binding.owner_user_id != self._owner:
                raise ValueError("Wrong commercial owner.")
            return checked
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def _bound(self) -> None:
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def capture_target(
        self, execution: AutomaticResearchPlan
    ) -> tuple[dict[str, object], bytes, datetime]:
        """Capture owned input only; parsing and provider work follow SQL close."""
        self._active()
        if execution.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        document = read_phase_document(self._session, execution)
        self._active()
        return document

    def capture_expired(
        self, execution: AutomaticResearchPlan, phase: ProductPhaseClock
    ) -> tuple[dict[str, object], bytes, datetime]:
        """Read current custody for expiry closure, never dispatch permission."""
        self._active()
        if (
            execution.owner_user_id != self._owner
            or execution.version
            not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            or phase.phase not in {"commercial_target", "commercial_comparisons"}
        ):
            raise ResearchCostUnavailable()
        document = read_phase_document(
            self._session,
            execution,
            expired_phase=cast(
                Literal["commercial_target", "commercial_comparisons"], phase.phase
            ),
        )
        self._active()
        return document

    def bind_phase(self, phase: GamalyticPhaseBinding) -> GamalyticPhaseBinding:
        """Register current phase inventory without reserving supplier calls."""
        self._active()
        try:
            checked = GamalyticPhaseBinding.model_validate_json(canonical(phase))
            if checked.owner_user_id != self._owner:
                raise ValueError("Commercial phase belongs to another owner.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._bound()
        statement = (
            "SELECT gmi.bind_automatic_gamalytic_target(:owner,:attempt,:content)"
            if isinstance(checked.preview, AutomaticGamalyticTarget)
            else "SELECT gmi.bind_automatic_gamalytic_comparisons("
            ":owner,:attempt,:content)"
        )
        content = canonical(checked)
        saved = risk_command(
            self._session,
            text(statement),
            dict(owner=self._owner, attempt=checked.attempt_id, content=content),
        )
        if not isinstance(saved, (bytes, memoryview)) or bytes(saved) != content:
            raise ResearchCostUnavailable()
        return checked

    def read_phase_result(
        self, phase: GamalyticPhaseBinding
    ) -> GamalyticPhaseResult | None:
        """Read sealed bytes without renewing execution or source permissions."""
        self._active()
        try:
            phase = GamalyticPhaseBinding.model_validate_json(canonical(phase))
            if phase.owner_user_id != self._owner:
                raise ValueError("Wrong commercial phase owner.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._bound()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.read_automatic_gamalytic_phase_result("
                ":owner,:attempt,:phase,:binding)"
            ),
            dict(
                owner=self._owner,
                attempt=phase.attempt_id,
                phase=phase.preview.phase.phase,
                binding=phase.sha256,
            ),
        )
        self._active()
        if raw is None:
            return None
        try:
            if not isinstance(raw, (bytes, memoryview)) or not 0 < len(raw) <= 524288:
                raise ValueError("Commercial result bytes unavailable.")
            result = GamalyticPhaseResult.model_validate_json(bytes(raw))
            if result.binding != phase or canonical(result) != bytes(raw):
                raise ValueError("Commercial result binding or bytes differ.")
            return result
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def expire_phase(
        self, execution: AutomaticResearchPlan, phase: ProductPhaseClock
    ) -> GamalyticPhaseResult | None:
        """Seal registered journals; None explicitly means no registered phase."""
        self._active()
        if (
            execution.owner_user_id != self._owner
            or execution.version
            not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            or phase.phase not in {"commercial_target", "commercial_comparisons"}
        ):
            raise ResearchCostUnavailable()
        self._bound()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.expire_automatic_gamalytic_phase("
                ":owner,:attempt,:execution,:phase)"
            ),
            dict(
                owner=self._owner,
                attempt=execution.attempt_id,
                execution=execution.sha256,
                phase=phase.phase,
            ),
        )
        self._active()
        if raw is None:
            return None
        try:
            if not isinstance(raw, (bytes, memoryview)) or not 0 < len(raw) <= 524288:
                raise ValueError("Commercial expiry result bytes unavailable.")
            result = GamalyticPhaseResult.model_validate_json(bytes(raw))
            if (
                canonical(result) != bytes(raw)
                or result.binding.preview.phase != phase
                or GamalyticPhaseBinding.bind(execution, result.binding.preview)
                != result.binding
                or result.completed_at >= execution.deadline_at
            ):
                raise ValueError("Commercial expiry result differs from the request.")
            return result
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def seal_unstarted(self, phase: GamalyticPhaseBinding) -> GamalyticPhaseResult:
        """Atomically record expired untouched scope, or reuse its exact seal."""
        self._active()
        try:
            phase = GamalyticPhaseBinding.model_validate_json(canonical(phase))
            if phase.owner_user_id != self._owner:
                raise ValueError("Wrong commercial phase owner.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._bound()
        raw = risk_command(
            self._session,
            text("SELECT gmi.seal_unstarted_gamalytic_phase(:owner,:attempt,:content)"),
            dict(owner=self._owner, attempt=phase.attempt_id, content=canonical(phase)),
        )
        self._active()
        try:
            if not isinstance(raw, (bytes, memoryview)) or not 0 < len(raw) <= 524288:
                raise ValueError("Commercial expiry seal unavailable.")
            result = GamalyticPhaseResult.model_validate_json(bytes(raw))
            if result.binding != phase or canonical(result) != bytes(raw):
                raise ValueError("Commercial expiry seal differs.")
            return result
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def publish_phase_result(
        self, result: GamalyticPhaseResult
    ) -> GamalyticPhaseResult:
        """Seal exact terminal journals; the caller still owns the commit."""
        self._active()
        try:
            checked = GamalyticPhaseResult.model_validate_json(canonical(result))
            content = canonical(checked)
            if checked.binding.owner_user_id != self._owner or len(content) > 524288:
                raise ValueError("Commercial publication is outside its bound.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._bound()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.publish_automatic_gamalytic_phase(:owner,:attempt,:content)"
            ),
            dict(
                owner=self._owner,
                attempt=checked.binding.attempt_id,
                content=content,
            ),
        )
        if not isinstance(raw, (bytes, memoryview)) or bytes(raw) != content:
            raise ResearchCostUnavailable()
        self._active()
        return checked

    def reserve(
        self, phase: GamalyticPhaseBinding, operation: UUID
    ) -> GamalyticCollectionRecord:
        """Reserve only one derived call; replay never grants another dispatch."""
        self._active()
        try:
            checked = GamalyticPhaseBinding.model_validate_json(canonical(phase))
            calls = tuple(c for c in checked.calls if c.operation_id == operation)
            if checked.owner_user_id != self._owner or len(calls) != 1:
                raise ValueError("Commercial reservation is outside the owned phase.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        if isinstance(checked.preview, AutomaticGamalyticTarget):
            result = reserve_target(self._session, checked)
            if result is None:
                raise ResearchCostUnavailable()
            return self._checked(result)
        self._bound()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.reserve_automatic_gamalytic_comparison("
                ":owner,:attempt,:content,:operation)"
            ),
            dict(
                owner=self._owner,
                attempt=checked.attempt_id,
                content=canonical(checked),
                operation=operation,
            ),
        )
        try:
            if not isinstance(raw, dict) or set(raw) != _KEYS:
                raise ValueError("Missing commercial reservation acknowledgement.")
            content = json.dumps(raw, ensure_ascii=False, allow_nan=False)
            if len(content.encode("utf-8")) > 65536:
                raise ValueError("Commercial reservation exceeds its bound.")
            result = GamalyticCollectionRecord.model_validate_json(content)
            if result.binding != calls[0]:
                raise ValueError("Commercial reservation belongs to another call.")
            return result
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def require_current(self, expected: GamalyticCollectionRecord) -> None:
        checked = self._checked(expected)
        self._bound()
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.require_automatic_gamalytic_call("
                ":owner,:operation,:binding)"
            ),
            dict(
                owner=self._owner,
                operation=checked.binding.operation_id,
                binding=checked.binding.sha256,
            ),
        )
        if result is not True:
            raise ResearchCostUnavailable()

    def command(
        self,
        expected: GamalyticCollectionRecord,
        action: GamalyticAction,
        *,
        observation: CollectionObservation | None = None,
        snapshot: GamalyticDetailSnapshot | None = None,
        reason: GamalyticReason | None = None,
    ) -> GamalyticCollectionRecord:
        checked = self._checked(expected)
        try:
            if (
                action
                not in {
                    "dispatch",
                    "observe",
                    "publish",
                    "fail",
                    "transport_failed",
                    "release",
                }
                or (action == "observe") != (observation is not None)
                or (action == "publish") != (snapshot is not None)
                or (action in {"fail", "transport_failed", "release"})
                != (reason is not None)
            ):
                raise ValueError("Commercial command shape differs.")
            # Validate transition semantics without treating this local value as
            # a clock or dispatch permit. SQL owns current time and authority.
            stamp = max(
                checked.receipt.updated_at,
                snapshot.retrieved_at if snapshot else checked.receipt.updated_at,
            )
            _advance(checked, action, stamp, observation, snapshot, reason)
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._bound()
        if action == "dispatch":
            bind_source_turn(self._session, self._owner)
        payload = (
            canonical(observation)
            if observation is not None
            else canonical(snapshot)
            if snapshot is not None
            else json.dumps(
                {"reason": reason}, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            if reason is not None
            else None
        )
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.automatic_gamalytic_collection_command("
                ":owner,:operation,:binding,:revision,:action,:content)"
            ),
            dict(
                owner=self._owner,
                operation=checked.binding.operation_id,
                binding=checked.binding.sha256,
                revision=checked.revision,
                action=action,
                content=payload,
            ),
        )
        try:
            if not isinstance(raw, dict) or set(raw) != _KEYS:
                raise ValueError("Missing commercial acknowledgement.")
            content = json.dumps(raw, ensure_ascii=False, allow_nan=False)
            if len(content.encode("utf-8")) > 65536:
                raise ValueError("Commercial acknowledgement exceeds its bound.")
            result = GamalyticCollectionRecord.model_validate_json(content)
            receipt = _advance(
                checked,
                action,
                result.receipt.updated_at,
                observation,
                snapshot,
                reason,
            )
            prior, quota = checked.allowance, result.allowance
            increments = action in {
                "dispatch",
                "observe",
                "transport_failed",
                "release",
            }
            if (
                result.binding != checked.binding
                or result.revision != checked.revision + 1
                or result.receipt != receipt
                or result.snapshot != snapshot
                or quota.created_at != prior.created_at
                or quota.revision != prior.revision + int(increments)
                or quota.updated_at < prior.updated_at
                or (action != "dispatch" and quota.dispatched_at != prior.dispatched_at)
                or (not increments and quota != prior)
            ):
                raise ValueError("Commercial acknowledgement differs from command.")
            return result
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None


def _advance(
    prior: GamalyticCollectionRecord,
    action: GamalyticAction,
    stamp: datetime,
    observation: CollectionObservation | None,
    snapshot: GamalyticDetailSnapshot | None,
    reason: GamalyticReason | None,
) -> GamalyticCollectionReceipt:
    receipt, binding = prior.receipt, prior.binding
    if action == "dispatch":
        return receipt.dispatch(binding, stamp)
    if action == "observe" and observation is not None:
        return receipt.observe(observation, stamp)
    if action == "publish" and snapshot is not None:
        return receipt.project(binding, snapshot, stamp)
    if action == "fail" and reason in {
        "gamalytic_timeout",
        "gamalytic_rate_limited",
        "gamalytic_unavailable",
        "gamalytic_upstream",
        "gamalytic_response_invalid",
    }:
        return receipt.fail(binding, cast(GamalyticOrdinaryFailure, reason), stamp)
    if action == "transport_failed" and reason in {
        "gamalytic_timeout",
        "gamalytic_upstream",
    }:
        return receipt.transport_failed(
            binding, cast(GamalyticTransportFailure, reason), stamp
        )
    if action == "release" and reason in {"source_queue_busy", "source_wait_expired"}:
        return receipt.release(binding, cast(GamalyticQueueOmission, reason), stamp)
    raise ValueError("Commercial transition unavailable.")
