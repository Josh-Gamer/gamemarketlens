"""Immutable per-attempt commercial phase custody, before any source reservation.

An envelope preserves the fixed derived inventory, including zero-call outcomes.
It is not a replacement for independent stored-input and live execution guards.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from game_market_intel.product_job_commands import canonical_json
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
)
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed

type CommercialPreview = Annotated[
    AutomaticGamalyticTarget | AutomaticGamalyticComparisons,
    Field(discriminator="version"),
]


class GamalyticPhaseBinding(Closed):
    version: Literal["gamalytic-phase-binding-v1"] = "gamalytic-phase-binding-v1"
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    execution_sha256: Hash
    policy_sha256: Hash
    preview: CommercialPreview

    @property
    def calls(self) -> tuple[GamalyticCollectionBinding, ...]:
        preview = self.preview
        if isinstance(preview, AutomaticGamalyticTarget):
            return () if preview.collection is None else (preview.collection,)
        return tuple(s.collection for s in preview.subjects if s.collection is not None)

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @model_validator(mode="after")
    def coherent(self) -> Self:
        preview = self.preview
        operation = uuid5(
            self.attempt_id,
            f"gamalytic:{preview.phase.phase}:" + self.execution_sha256,
        )
        if (
            not self.owner_user_id.int
            or not self.attempt_id.int
            or preview.execution_sha256 != self.execution_sha256
            or preview.operation_id != operation
            or any(
                c.owner_user_id != self.owner_user_id
                or c.attempt_id != self.attempt_id
                or c.request_sha256 != self.request_sha256
                or c.parent_execution_sha256 != self.execution_sha256
                or c.policy_sha256 != self.policy_sha256
                or c.operation_id
                != (
                    operation
                    if isinstance(preview, AutomaticGamalyticTarget)
                    else uuid5(operation, c.request.subject_id)
                )
                for c in self.calls
            )
            or len(canonical_json(self.model_dump(mode="json"))) > 65536
        ):
            raise ValueError("Commercial phase custody differs from its owned calls.")
        return self

    @classmethod
    def bind(
        cls,
        execution: AutomaticResearchPlan,
        preview: AutomaticGamalyticTarget | AutomaticGamalyticComparisons,
    ) -> Self:
        """Wrap an independently derived preview without renewing its authority."""
        commercial = execution.policy.gamalytic
        if (
            execution.version
            not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            or commercial is None
            or (
                isinstance(preview, AutomaticGamalyticComparisons)
                and preview.maximum_calls != commercial.maximum_comparison_details
            )
        ):
            raise ValueError("Commercial phase plan is unavailable.")
        result = cls(
            owner_user_id=execution.owner_user_id,
            attempt_id=execution.attempt_id,
            request_sha256=execution.request_sha256,
            execution_sha256=execution.sha256,
            policy_sha256=execution.policy.sha256,
            preview=preview,
        )
        permission = execution.collection_permission("gamalytic")
        if any(
            c.permission != permission
            or c.supplier_allowance_sha256 != commercial.supplier_allowance_sha256
            or c.source_charge != commercial.source_charge
            for c in result.calls
        ):
            raise ValueError("Commercial phase source allowance differs.")
        return result
