"""Detached report-owned commercial reading, independent of later model stages.

Capture must come from an authenticated read of the active original, immutable
plan, product attempt and phase seals in one transaction. This pure boundary
does not establish SQL custody, grant execution, or recalculate product success.
The delivery owner must recheck access and recapture before releasing content.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    GamalyticPresentation,
    present_gamalytic_phase,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.audience_read_snapshot import (
    AudienceReadSlot,
    present_owned_audience,
)

type CommercialReadPhase = Literal["commercial_target", "commercial_comparisons"]


class CommercialReadSlot(Closed):
    phase: CommercialReadPhase
    # Missing saved bytes do not prove failure, no evidence, or work in progress.
    state: Literal["saved", "not_saved"]
    material: GamalyticPresentation | None


class CommercialReportPresentation(Closed):
    version: Literal["commercial-report-reader-v1"] = "commercial-report-reader-v1"
    original_sha256: Hash
    phases: tuple[CommercialReadSlot, ...] = Field(min_length=1, max_length=2)
    # Omit the field for historical plans; do not retrofit an absence claim.
    audience: AudienceReadSlot | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


@dataclass(frozen=True, slots=True, repr=False)
class CommercialComparisonReadSeal:
    """Independently captured B custody, not copied from the commercial payload."""

    run_id: UUID
    binding_sha256: str
    bundle_sha256: str
    collected_at: datetime


@dataclass(frozen=True, slots=True, repr=False)
class StoredCommercialReadPhase:
    phase: CommercialReadPhase
    content: bytes | None
    sha256: str | None

    def validate(self) -> GamalyticPhaseResult | None:
        if self.content is None:
            if self.sha256 is not None:
                raise ValueError("Missing commercial content has an inconsistent seal.")
            return None
        if (
            type(self.content) is not bytes
            or not 0 < len(self.content) <= 524288
            or hashlib.sha256(self.content).hexdigest() != self.sha256
        ):
            raise ValueError("Commercial read bytes differ from their stored seal.")
        value = GamalyticPhaseResult.model_validate_json(self.content)
        if (
            value.sha256 != self.sha256
            or value.binding.preview.phase.phase != self.phase
        ):
            raise ValueError("Commercial read phase differs from its stored key.")
        return value


@dataclass(frozen=True, slots=True, repr=False)
class StoredCommercialReportSnapshot:
    owner: UUID
    report_id: str
    execution_content: bytes
    execution_sha256: str
    attempt: ProductAttempt
    phases: tuple[StoredCommercialReadPhase, ...]
    comparison: CommercialComparisonReadSeal | None
    audience_input: bytes | None = None

    def present(
        self,
        canonical: bytes,
        *,
        channel: Literal["web", "pdf"],
        now: datetime,
        check: Callable[[], None],
    ) -> CommercialReportPresentation:
        check()
        utc(now)
        require_report_id(self.report_id)
        if (
            channel not in {"web", "pdf"}
            or type(self.execution_content) is not bytes
            or not 0 < len(self.execution_content) <= 65536
            or hashlib.sha256(self.execution_content).hexdigest()
            != self.execution_sha256
            or type(canonical) is not bytes
            or not 0 < len(canonical) <= 1048576
        ):
            raise ValueError("Commercial report read envelope is unavailable.")
        plan = AutomaticResearchPlan.model_validate_json(self.execution_content)
        attempt = ProductAttempt.model_validate_json(self.attempt.model_dump_json())
        original = attempt.original
        document = JointReportExport.model_validate_json(canonical)
        policy = plan.policy.gamalytic
        if (
            plan.version
            not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            or policy is None
            or plan.sha256 != self.execution_sha256
            or plan.owner_user_id != self.owner
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (self.owner, plan.attempt_id, plan.request_sha256)
            or attempt.kind != "report"
            or original is None
            or original.report_id != self.report_id
            or document.report.report_id != self.report_id
            or hashlib.sha256(canonical).hexdigest() != original.content_sha256
            or fingerprint(
                document.descriptor.scope.research_object.model_dump(mode="json")
            )
            != plan.selected_object_sha256
            or not plan.created_at <= original.bound_at < plan.deadline_at
            or document.report.generated_at > original.bound_at
            or now < original.bound_at
            or not isinstance(attempt.execution_budget, AutomaticProductBudget)
            or attempt.execution_budget != plan.budget
        ):
            raise ValueError("Commercial report read differs from its owned original.")
        expected = (
            ("commercial_target", "commercial_comparisons")
            if policy.maximum_comparison_details
            else ("commercial_target",)
        )
        if tuple(row.phase for row in self.phases) != expected:
            raise ValueError("Commercial reader must retain every planned phase slot.")
        values = tuple(row.validate() for row in self.phases)
        available = tuple(row for row in values if row is not None)
        if available:
            # Reuse cross-phase identity/order protections without requiring a
            # later comparison result, news model output, or strategic artifact.
            CommercialStrategySources(phases=available)
        for value in available:
            check()
            binding, preview = value.binding, value.binding.preview
            if (
                (binding.owner_user_id, binding.attempt_id, binding.request_sha256)
                != (self.owner, plan.attempt_id, plan.request_sha256)
                or binding.execution_sha256 != plan.sha256
                or binding.policy_sha256 != plan.policy.sha256
                or preview.phase.started_at < plan.created_at
                or preview.phase.deadline_at > plan.deadline_at
                or value.completed_at >= plan.deadline_at
                or value.completed_at > now
                or any(
                    call.permission != plan.collection_permission("gamalytic")
                    or call.supplier_allowance_sha256
                    != policy.supplier_allowance_sha256
                    or call.source_charge != policy.source_charge
                    for call in binding.calls
                )
            ):
                raise ValueError("Saved commercial phase differs from its frozen plan.")
            if isinstance(preview, AutomaticGamalyticComparisons):
                seal = self.comparison
                if (
                    seal is None
                    or preview.original_sha256 != original.content_sha256
                    or preview.maximum_calls != policy.maximum_comparison_details
                    or preview.collection_run_id != seal.run_id
                    or preview.collection_binding_sha256 != seal.binding_sha256
                    or preview.bundle_sha256 != seal.bundle_sha256
                    or not original.bound_at
                    <= utc(seal.collected_at)
                    <= preview.phase.started_at
                ):
                    raise ValueError(
                        "Commercial comparison lacks exact saved B custody."
                    )
            elif value.completed_at > original.bound_at:
                raise ValueError("Saved target material postdates its original report.")
        result = CommercialReportPresentation(
            original_sha256=original.content_sha256,
            phases=tuple(
                CommercialReadSlot(
                    phase=slot.phase,
                    state="not_saved" if value is None else "saved",
                    material=None
                    if value is None
                    else present_gamalytic_phase(
                        value,
                        owner_user_id=self.owner,
                        channel=channel,
                        now=now,
                        check=check,
                    ),
                )
                for slot, value in zip(self.phases, values, strict=True)
            ),
            audience=present_owned_audience(
                self.audience_input,
                plan=plan,
                attempt=attempt,
                canonical=canonical,
                channel=channel,
                now=now,
                check=check,
            ),
        )
        check()
        return result
