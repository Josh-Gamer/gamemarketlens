"""Readback of one atomic commercial collection and supplier allowance.

The storage owner must commit quota transitions together with this journal.
These values validate that acknowledgement; they are not execution authority.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticAllowanceOutcome,
    GamalyticCollectionReceipt,
    GamalyticProjectionOutcome,
    GamalyticTransportOutcome,
)
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot
from game_market_intel.sources.itad_projection import Closed


class GamalyticCollectionRecord(Closed):
    version: Literal["gamalytic-collection-record-v1"] = (
        "gamalytic-collection-record-v1"
    )
    binding: GamalyticCollectionBinding
    revision: int = Field(ge=1, le=4)
    receipt: GamalyticCollectionReceipt
    allowance: GamalyticAllowanceReservation
    snapshot: GamalyticDetailSnapshot | None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        binding, receipt, allowance = self.binding, self.receipt, self.allowance
        denied = isinstance(receipt.outcome, GamalyticAllowanceOutcome)
        transport = isinstance(receipt.outcome, GamalyticTransportOutcome)
        projection = isinstance(receipt.outcome, GamalyticProjectionOutcome)
        states = {
            "reserved": "reserved",
            "dispatched": "dispatched",
            # A received response is known even if later validation/save fails.
            "returned": "finished",
            "settled": "finished",
            "released": "denied" if denied else "released",
        }
        revisions = {
            "reserved": 1,
            "dispatched": 2,
            "returned": 3,
            "settled": 3 if transport else 4,
            "released": 1 if denied else 2,
        }
        if (
            receipt.binding_sha256 != binding.sha256
            or allowance.binding_sha256 != binding.sha256
            or allowance.allowance_sha256 != binding.supplier_allowance_sha256
            or allowance.operation_id != binding.operation_id
            or allowance.owner_user_id != binding.owner_user_id
            or allowance.attempt_id != binding.attempt_id
            or allowance.state != states[receipt.state]
            or self.revision != revisions[receipt.state]
            or not binding.created_at <= allowance.created_at < binding.deadline_at
            or allowance.updated_at > receipt.updated_at
            or (
                receipt.state != "settled"
                and allowance.updated_at != receipt.updated_at
            )
            or (transport and allowance.updated_at != receipt.updated_at)
            or (
                allowance.dispatched_at is not None
                and allowance.dispatched_at >= binding.deadline_at
            )
            or projection != (self.snapshot is not None)
        ):
            raise ValueError("Gamalytic collection and allowance differ.")
        if self.snapshot is not None:
            if (
                allowance.dispatched_at is None
                or self.snapshot.retrieved_at < allowance.dispatched_at
            ):
                raise ValueError("Gamalytic evidence predates its dispatch.")
            # Reconstruct only the deterministic projection check, not a dispatch.
            prior = GamalyticCollectionReceipt(
                binding_sha256=binding.sha256,
                state="returned",
                updated_at=allowance.updated_at,
                observation=receipt.observation,
            )
            if prior.project(binding, self.snapshot, receipt.updated_at) != receipt:
                raise ValueError("Gamalytic saved evidence differs from its receipt.")
        return self

    @classmethod
    def start(
        cls,
        binding: GamalyticCollectionBinding,
        allowance: GamalyticAllowanceReservation,
    ) -> Self:
        """Register an acknowledged reservation or a durable ordinary denial.

        The caller must commit this initial record and the reservation together.
        Existing dispatched/finished/released work is read back, never restarted.
        """
        if allowance.state not in {"reserved", "denied"}:
            raise ValueError("An existing Gamalytic call cannot be registered again.")
        denied = allowance.state == "denied"
        return cls(
            binding=binding,
            revision=1,
            receipt=GamalyticCollectionReceipt(
                binding_sha256=binding.sha256,
                state="released" if denied else "reserved",
                updated_at=allowance.updated_at,
                outcome=GamalyticAllowanceOutcome() if denied else None,
            ),
            allowance=allowance,
            snapshot=None,
        )
