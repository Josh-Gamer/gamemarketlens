"""Explicit review of one native source relationship for an owned selection."""

from __future__ import annotations

import re
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.joint_selection import JointSelection
from game_market_intel.sources.itad_projection import Closed, valid_uuid
from game_market_intel.sources.native_game_record import NativeGameRecord


class NativeBindingRequest(Closed):
    action: Literal["review_source"]
    stage: Literal["inspect", "confirm"]
    selection: JointSelection
    provider: Literal["opencritic", "itad", "steam_store"]
    provider_id: str = Field(min_length=1, max_length=36)
    record: NativeGameRecord | None = None

    @model_validator(mode="after")
    def exact_request(self) -> Self:
        if self.provider == "itad":
            valid_uuid(self.provider_id)
        elif re.fullmatch(r"[1-9][0-9]{0,9}", self.provider_id) is None or int(
            self.provider_id
        ) > (4_294_967_295 if self.provider == "steam_store" else 2_147_483_647):
            raise ValueError("Source ID is invalid.")
        if self.stage == "inspect":
            if self.record is not None:
                raise ValueError("Inspection cannot confirm a record.")
        elif (
            self.record is None
            or self.record.provider != self.provider
            or self.record.provider_id != self.provider_id
        ):
            raise ValueError("Confirmation must name the inspected source record.")
        return self


class NativeBindingReview(Closed):
    operation: Literal["native_source_review"] = "native_source_review"
    selection: JointSelection
    record: NativeGameRecord
    conflict: Literal["steam_identity_conflict", "existing_binding_conflict"] | None
    report_generated: Literal[False] = False
