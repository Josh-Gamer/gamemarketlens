"""Permission-bound news excerpts for future C composition, not event assertions."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    StrategyEvidence,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_news import (
    NEWS_BYTES,
    NEWS_ITEMS,
    SteamNewsItem,
    SteamNewsRequest,
    SteamNewsSnapshot,
)

Identity = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]


class NewsExcerptUse(Closed):
    """A resolved exact-item purpose decision; never inferred from API access."""

    version: Literal["news-excerpt-use-v1"] = "news-excerpt-use-v1"
    owner_user_id: Identity
    product_request_id: Identity
    request_sha256: Hash
    item_sha256: Hash
    gid: str = Field(pattern=r"^[0-9]{1,20}$")
    authorization_reference: str = Field(min_length=1, max_length=160)
    storage: Literal[True]
    model_text: bool
    display: bool
    export: bool
    synthetic: bool
    custody: Literal["report_manual_deletion", "external_deadline"]
    retention_until: datetime | None

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def explicit_custody(self) -> Self:
        if (self.retention_until is None) != (self.custody == "report_manual_deletion"):
            raise ValueError("News custody requires its explicit retention basis.")
        return self


class RetainedNewsExcerpt(Closed):
    version: Literal["retained-news-excerpt-v1"] = "retained-news-excerpt-v1"
    request: SteamNewsRequest
    item: SteamNewsItem
    use: NewsExcerptUse
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=NEWS_BYTES)
    # A response hash is not a retained original response or a full article.
    capture_extent: Literal["bounded_projection_only"] = "bounded_projection_only"
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_binding(self) -> Self:
        if (
            self.use.request_sha256 != fingerprint(self.request.model_dump(mode="json"))
            or self.use.item_sha256 != fingerprint(self.item.model_dump(mode="json"))
            or self.use.gid != self.item.gid
            or self.item.ordinal >= self.request.count
            or not self.request.window_start
            <= self.item.published_at
            <= self.request.window_end
            <= self.retrieved_at
            or (
                self.use.retention_until is not None
                and self.use.retention_until <= self.retrieved_at
            )
        ):
            raise ValueError("News excerpt identity, purpose or custody mismatch.")
        return self

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def publication_id(self) -> str:
        identity = [self.request.subject_id, self.request.steam_app_id, self.item.gid]
        return "news-" + fingerprint(identity)[:24]

    @property
    def evidence_id(self) -> str:
        # Distinct retained revisions must not share an evidence reference.
        return "e-news-" + self.sha256[:24]

    def require_retained(self, owner_user_id: str, now: datetime) -> None:
        utc(now)
        if (
            self.use.owner_user_id != owner_user_id
            or now < self.retrieved_at
            or (
                self.use.retention_until is not None and now >= self.use.retention_until
            )
        ):
            raise ValueError("Owned news excerpt retention is unavailable.")

    def evidence(self, owner_user_id: str, now: datetime) -> StrategyEvidence:
        self.require_retained(owner_user_id, now)
        return StrategyEvidence(
            evidence_id=self.evidence_id,
            subject_id=self.request.subject_id,
            source_id=f"s-news-{self.request.steam_app_id}",
            source_url=self.item.reading_url,
            attribution=self.item.feed_label,
            original_fact_id="news-" + self.item.gid,
            locator="/item/excerpt",
            section="recent_developments",
            statement=self.item.excerpt,
            observed_at=self.retrieved_at,
            time_basis="retrieved_snapshot",
            retrieved_at=self.retrieved_at,
            original_sha256=self.sha256,
            content_sha256=self.item.excerpt_sha256,
            nature="testimony",
            reading_extent="bounded_excerpt",
            model_allowed=self.use.model_text,
            web_allowed=self.use.display,
            pdf_allowed=self.use.export,
        )


def retain_news_excerpts(
    snapshot: SteamNewsSnapshot,
    uses: tuple[NewsExcerptUse, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    now: datetime,
    check: Callable[[SteamNewsSnapshot, tuple[NewsExcerptUse, ...]], None],
) -> tuple[RetainedNewsExcerpt, ...]:
    """Only exact approved items survive; ungranted titles/text are not copied.

    The product owner must resolve identity and current source-purpose policy,
    including third-party feed rights, before passing this mandatory check.
    Collection admission is separate and must already precede transport. No
    grant here renews old custody, authorizes collection or proves authorship.
    """
    utc(now)
    items = {row.gid: row for row in snapshot.items}
    if len(uses) > NEWS_ITEMS or len({row.gid for row in uses}) != len(uses):
        raise ValueError("Duplicate or oversized news purpose decisions.")
    retained = []
    for use in uses:
        item = items.get(use.gid)
        if (
            item is None
            or use.owner_user_id != owner_user_id
            or use.product_request_id != product_request_id
            or use.synthetic != synthetic
        ):
            raise ValueError("News purpose decision is outside the owned request.")
        value = RetainedNewsExcerpt(
            request=snapshot.request,
            item=item,
            use=use,
            retrieved_at=snapshot.retrieved_at,
            response_sha256=snapshot.response_sha256,
            response_bytes=snapshot.response_bytes,
        )
        value.require_retained(owner_user_id, now)
        retained.append(value)
    check(snapshot, uses)
    return tuple(sorted(retained, key=lambda value: value.item.ordinal))


def news_model_input(
    records: tuple[RetainedNewsExcerpt, ...], *, owner_user_id: str, now: datetime
) -> tuple[dict[str, object], ...]:
    """Reading permission is independent of storage; unknown event times stay null.

    Current report access and policy revocation remain the product owner's job.
    This mapper cannot publish, collect, renew a grant or join different runs.
    """
    utc(now)
    if len(records) > NEWS_ITEMS or len({row.evidence_id for row in records}) != len(
        records
    ):
        raise ValueError("Duplicate or oversized news evidence.")
    if (
        len({row.use.product_request_id for row in records}) > 1
        or len({row.use.synthetic for row in records}) > 1
    ):
        raise ValueError("News evidence cannot mix product requests or test authority.")
    values: list[dict[str, object]] = []
    for record in records:
        record.require_retained(owner_user_id, now)
        if not record.use.model_text:
            continue
        values.append(
            {
                "evidence": record.evidence(owner_user_id, now).model_dump(mode="json"),
                "publication": {
                    "publication_id": record.publication_id,
                    "published_at": record.item.published_at.isoformat(),
                    "occurred_at": None,
                    "planned_for": None,
                    "updated_at": None,
                    "title": record.item.title,
                    "author": record.item.author,
                    "feed_name": record.item.feed_name,
                    "publisher_verified": False,
                    "reported_url_kind": record.item.reported_url_kind,
                    "reading_extent": "api_excerpt",
                    "locally_truncated": record.item.locally_truncated,
                    "source_locator": record.item.locator,
                    "response_sha256": record.response_sha256,
                    "capture_extent": record.capture_extent,
                },
            }
        )
    return tuple(values)
