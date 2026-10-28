"""Saved evidence refusal; descriptive metadata, never a fee or success receipt."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    OutcomeReason,
    SourceOutcome,
    Stream,
)


class SourceEvidenceGap(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    stream: Stream
    reason: OutcomeReason

    @model_validator(mode="after")
    def missing_evidence(self) -> Self:
        if self.reason in {"substantive_evidence", "partial_evidence"}:
            raise ValueError("An acquired source is not an evidence gap.")
        return self


class ProductEvidenceRefusal(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal[1] = 1
    run_id: UUID
    observed_at: datetime
    sources: tuple[SourceEvidenceGap, ...] = Field(min_length=6, max_length=6)

    @model_validator(mode="after")
    def exact_source_inventory(self) -> Self:
        if (
            not self.run_id.int
            or self.observed_at.utcoffset() != timedelta(0)
            or tuple(source.stream for source in self.sources) != STREAMS
        ):
            raise ValueError("Evidence refusal requires an exact source inventory.")
        return self

    @classmethod
    def from_outcomes(
        cls, run_id: UUID, observed_at: datetime, outcomes: tuple[SourceOutcome, ...]
    ) -> Self:
        if tuple(outcome.stream for outcome in outcomes) != STREAMS or any(
            outcome.disposition == "acquired"
            or outcome.coverage is not None
            or outcome.retained_count not in (None, 0)
            for outcome in outcomes
        ):
            raise ValueError("Evidence refusal cannot discard acquired evidence.")
        return cls(
            run_id=run_id,
            observed_at=observed_at,
            sources=tuple(
                SourceEvidenceGap(stream=outcome.stream, reason=outcome.reason)
                for outcome in outcomes
            ),
        )

    def public(self) -> dict[str, object]:
        # No execution ID, credential, raw response or private input is exposed.
        return {
            "version": self.version,
            "reason": "insufficient_evidence",
            "sources": [source.model_dump(mode="json") for source in self.sources],
        }
