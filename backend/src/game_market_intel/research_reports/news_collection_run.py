"""C source journal projection; known transport is not a saved C outcome."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import NEWS_BYTES


class NewsCollectionRun(Closed):
    version: Literal["news-collection-run-v1"] = "news-collection-run-v1"
    run_id: UUID
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original_sha256: Hash
    execution_sha256: Hash
    binding_sha256: Hash
    binding: AutomaticNewsBinding
    collection_receipts: tuple[NewsCollectionReceipt, ...] = Field(max_length=6)
    state: Literal["collecting", "known", "failed", "uncertain"]
    revision: int = Field(ge=1, le=128)
    created_at: datetime
    updated_at: datetime
    source_deadline_at: datetime
    closed_at: datetime | None
    _utc = field_validator("created_at", "updated_at", "source_deadline_at")(utc)

    @model_validator(mode="after")
    def exact_journal(self) -> Self:
        plan = self.binding.plan
        sources = plan.sources if plan is not None else ()
        if self.closed_at is not None:
            utc(self.closed_at)
        if (
            not all(
                value.int
                for value in (self.run_id, self.owner_user_id, self.attempt_id)
            )
            or self.binding_sha256 != self.binding.sha256
            or self.execution_sha256 != self.binding.execution_sha256
            or self.report_id != self.binding.original.report_id
            or self.original_sha256 != self.binding.original.content_sha256
            or self.created_at != self.binding.created_at
            or self.updated_at < self.created_at
            or self.source_deadline_at
            != self.created_at
            + timedelta(seconds=plan.collection_seconds if plan is not None else 0)
            or (
                plan is not None
                and (
                    self.owner_user_id != plan.owner_user_id
                    or self.attempt_id != plan.attempt_id
                    or self.request_sha256 != plan.request_sha256
                )
            )
            or len(self.collection_receipts) != len(sources)
            or (self.state == "collecting") != (self.closed_at is None)
            or (
                self.closed_at is not None
                and not self.created_at <= self.closed_at <= self.updated_at
            )
        ):
            raise ValueError("News collection ownership, time or inventory differs.")
        for source, receipt in zip(sources, self.collection_receipts, strict=True):
            if (
                receipt.source_sha256 != fingerprint(source.model_dump(mode="json"))
                or not self.created_at <= receipt.updated_at <= self.updated_at
                or (
                    receipt.observation is not None
                    and receipt.observation.received_bytes > NEWS_BYTES
                )
            ):
                raise ValueError("News collection source observation differs.")
        unresolved = any(
            row.state in {"dispatched", "returned"} for row in self.collection_receipts
        )
        if (
            (self.state == "uncertain" and not unresolved)
            or (self.state in {"known", "failed"} and unresolved)
            or (
                self.state == "known"
                and any(
                    row.state not in {"settled", "released"} or row.outcome is None
                    for row in self.collection_receipts
                )
            )
        ):
            raise ValueError("News collection closure cannot hide unknown outcomes.")
        return self
