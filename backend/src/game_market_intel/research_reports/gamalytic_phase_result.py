"""Commercial phase readback over exact journals, never dispatch authority.

V1 contains terminal calls. V2 additionally preserves dispatched/unknown calls.
V3 records a phase-expiry outcome at its actual finalization time; calls without
journals are explicit omissions, while retained records and unknowns stay intact.
Only the owned publisher may prove absent journals, takeover and expiry. This
value alone never grants recovery, dispatch, fee clearance or product success.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.gamalytic_detail import GamalyticDetailSnapshot
from game_market_intel.sources.itad_projection import Closed


class GamalyticPhaseResult(Closed):
    version: Literal[
        "gamalytic-phase-result-v1",
        "gamalytic-phase-result-v2",
        "gamalytic-phase-result-v3",
    ] = "gamalytic-phase-result-v1"
    binding: GamalyticPhaseBinding
    records: tuple[GamalyticCollectionRecord, ...] = Field(max_length=5)
    completed_at: datetime
    _utc = field_validator("completed_at")(utc)

    @model_validator(mode="after")
    def complete_inventory(self) -> Self:
        phase = self.binding.preview.phase
        expired = self.version == "gamalytic-phase-result-v3"
        unknown = any(record.receipt.state == "dispatched" for record in self.records)
        operations = {record.binding.operation_id for record in self.records}
        expected = (
            tuple(
                call for call in self.binding.calls if call.operation_id in operations
            )
            if expired
            else self.binding.calls
        )
        if (
            (not expired and (self.version == "gamalytic-phase-result-v2") != unknown)
            or tuple(record.binding for record in self.records) != expected
            or not (
                self.completed_at >= phase.deadline_at
                if expired
                else phase.started_at <= self.completed_at < phase.deadline_at
            )
            or any(
                record.receipt.state not in {"settled", "released", "dispatched"}
                or not phase.started_at
                <= record.receipt.updated_at
                <= self.completed_at
                for record in self.records
            )
        ):
            raise ValueError("Commercial phase result does not cover its fixed calls.")
        return self

    @property
    def snapshots(self) -> tuple[GamalyticDetailSnapshot, ...]:
        """Retained projections; callers still apply their source-use permissions."""
        return tuple(r.snapshot for r in self.records if r.snapshot is not None)

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))
