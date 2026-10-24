"""Source-only run custody; no model reservation, execution slot or refund."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.collection_receipt import (
    COLLECTION_TERMINAL,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed


class CompetitionCollectionRun(Closed):
    version: Literal["competition-collection-run-v1"] = "competition-collection-run-v1"
    run_id: UUID
    owner_user_id: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    binding_sha256: Hash
    plan: CompetitionPlan
    state: Literal["collecting", "collected", "failed", "uncertain"]
    collection_receipts: tuple[CollectionReceipt, ...] = Field(
        min_length=1, max_length=30
    )
    created_at: datetime
    updated_at: datetime
    deadline_at: datetime
    closed_at: datetime | None
    bundle_sha256: Hash | None
    _utc = field_validator("created_at", "updated_at", "deadline_at")(utc)

    @field_validator("closed_at")
    @classmethod
    def closed_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else utc(value)

    @property
    def collection_seconds(self) -> int:
        return CompetitionBudget(
            len(self.plan.profiles), len(self.plan.histories)
        ).collection_seconds

    @model_validator(mode="after")
    def lifecycle(self) -> Self:
        unresolved = collection_unresolved(self.collection_receipts)
        ready = not unresolved and all(
            row.state in COLLECTION_TERMINAL for row in self.collection_receipts
        )
        if (
            not self.run_id.int
            or not self.plan.supports_collection_lifecycle
            or self.deadline_at - self.created_at
            > timedelta(seconds=self.collection_seconds)
            or self.owner_user_id != self.plan.model_plan.owner_user_id
            or tuple(row.call for row in self.collection_receipts) != self.plan.calls
            or not self.created_at < self.deadline_at
            or self.updated_at < self.created_at
            or (
                self.closed_at is not None
                and not self.created_at <= self.closed_at <= self.updated_at
            )
            or (self.state == "collecting") != (self.closed_at is None)
            or (self.state == "collected") != (self.bundle_sha256 is not None)
            or (self.state in {"collected", "failed"} and not ready)
            or (self.state == "uncertain" and not unresolved)
            or (
                self.state == "collected"
                and self.closed_at is not None
                and self.closed_at > self.deadline_at
            )
        ):
            raise ValueError("Competition collection lifecycle is inconsistent.")
        return self
