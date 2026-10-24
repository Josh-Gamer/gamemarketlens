"""Permission-filtered C projection custody, without unapproved source prose.

This representation is a durable verification input, not SQL authority. Its
original snapshot digest is sealed at publication while the full projection is
still available; withheld item hashes cannot reconstruct that projection later.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsProjectionOutcome,
)
from game_market_intel.research_reports.news_plan import PlannedNewsSource
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import (
    NEWS_BYTES,
    NEWS_ITEMS,
    SteamNewsItem,
    SteamNewsOmission,
    SteamNewsRequest,
    SteamNewsSnapshot,
)


class WithheldNewsItem(Closed):
    ordinal: int = Field(ge=0, lt=NEWS_ITEMS)
    item_sha256: Hash
    reason: Literal["feed_not_permitted"] = "feed_not_permitted"


class RetainedNewsProjection(Closed):
    version: Literal["retained-news-projection-v1"] = "retained-news-projection-v1"
    source_sha256: Hash
    snapshot_sha256: Hash
    request: SteamNewsRequest
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=NEWS_BYTES)
    returned_items: int = Field(ge=0, le=NEWS_ITEMS)
    items: tuple[SteamNewsItem, ...] = Field(max_length=NEWS_ITEMS)
    omissions: tuple[SteamNewsOmission, ...] = Field(max_length=NEWS_ITEMS)
    withheld: tuple[WithheldNewsItem, ...] = Field(max_length=NEWS_ITEMS)
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def complete_inventory(self) -> Self:
        ordinals = [
            row.ordinal
            for rows in (self.items, self.omissions, self.withheld)
            for row in rows
        ]
        if (
            sorted(ordinals) != list(range(self.returned_items))
            or self.returned_items > self.request.count
            or len({row.gid for row in self.items}) != len(self.items)
            or self.request.window_end > self.retrieved_at
            or any(
                not self.request.window_start
                <= row.published_at
                <= self.request.window_end
                for row in self.items
            )
        ):
            raise ValueError("Retained news projection has an incomplete inventory.")
        return self

    @classmethod
    def capture(
        cls, source: PlannedNewsSource, snapshot: SteamNewsSnapshot, *, now: datetime
    ) -> Self:
        source = PlannedNewsSource.model_validate_json(source.model_dump_json())
        snapshot = SteamNewsSnapshot.model_validate_json(snapshot.model_dump_json())
        value = cls(
            source_sha256=fingerprint(source.model_dump(mode="json")),
            snapshot_sha256=fingerprint(snapshot.model_dump(mode="json")),
            request=snapshot.request,
            retrieved_at=snapshot.retrieved_at,
            response_sha256=snapshot.response_sha256,
            response_bytes=snapshot.response_bytes,
            returned_items=snapshot.returned_items,
            items=tuple(
                row for row in snapshot.items if row.feed_name in source.feed_names
            ),
            omissions=snapshot.omissions,
            withheld=tuple(
                WithheldNewsItem(
                    ordinal=row.ordinal,
                    item_sha256=fingerprint(row.model_dump(mode="json")),
                )
                for row in snapshot.items
                if row.feed_name not in source.feed_names
            ),
        )
        value.require_source(source, now=now)
        return value

    def require_source(self, source: PlannedNewsSource, *, now: datetime) -> None:
        utc(now)
        if (
            self.source_sha256 != fingerprint(source.model_dump(mode="json"))
            or self.request != source.request
            or not self.request.window_end <= self.retrieved_at <= now
            or any(row.feed_name not in source.feed_names for row in self.items)
            or (
                source.permission.retention_until is not None
                and now >= source.permission.retention_until
            )
        ):
            raise ValueError("Retained news projection differs from source custody.")

    def classify(
        self, prior: NewsCollectionReceipt, source: PlannedNewsSource, *, now: datetime
    ) -> NewsCollectionReceipt:
        self.require_source(source, now=now)
        observation = prior.observation
        if (
            prior.source_sha256 != self.source_sha256
            or prior.state != "settled"
            or prior.outcome is not None
            or now < prior.updated_at
            or observation is None
            or observation.status_code != 200
            or not observation.body_complete
            or observation.received_bytes != self.response_bytes
        ):
            raise ValueError(
                "Retained projection lacks its settled source observation."
            )
        return NewsCollectionReceipt.model_validate(
            {
                **prior.model_dump(),
                "updated_at": now,
                "outcome": NewsProjectionOutcome(
                    snapshot_sha256=self.snapshot_sha256,
                    permitted_items=len(self.items)
                    if source.permission.model_text
                    else 0,
                ),
            }
        )
