"""Versioned ITAD change-log custody; no claim of daily or continuous coverage."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import (
    Closed,
    ItadBinding,
    ItadMoney,
    ItadNamedId,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

HISTORY_BYTES = 1_048_576
HISTORY_EVENTS = 512
HISTORY_SECONDS = 8.0


class HistoryRequest(Closed):
    version: Literal["itad-history-request-v1"] = "itad-history-request-v1"
    binding: ItadBinding | NativePriceBinding
    country: Literal["US"] = "US"
    currency: Literal["USD"] = "USD"
    platform: Literal["Windows"] = "Windows"
    shop: Literal[61] = 61
    window_start: datetime
    window_end: datetime
    # This extra finite lookback can locate a prior change, not prove that the
    # price was available on every following day.
    baseline_lookback_days: int = Field(default=30, ge=0, le=30)
    _utc = field_validator("window_start", "window_end")(utc)

    @model_validator(mode="after")
    def bounded_window(self) -> Self:
        if (
            not timedelta(0)
            < self.window_end - self.window_start
            <= timedelta(days=730)
        ):
            raise ValueError("History requires a positive bounded observation window.")
        return self

    @property
    def since(self) -> datetime:
        return self.window_start - timedelta(days=self.baseline_lookback_days)

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))


class HistoryUse(Closed):
    version: Literal[
        "strategic-itad-history-use-v1", "strategic-itad-history-use-v2"
    ] = "strategic-itad-history-use-v1"
    request_sha256: Hash
    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime
    # Explicit v2 report retention does not renew this finite collection permit.
    retention_until: datetime | None
    collection: bool
    storage: bool
    model_metrics: bool
    display: bool
    export: bool
    synthetic: bool
    _utc = field_validator("expires_at")(utc)

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def versioned_retention(self) -> Self:
        if (self.retention_until is None) != (
            self.version == "strategic-itad-history-use-v2"
        ):
            raise ValueError("History retention must match its explicit use version.")
        return self

    def authorize(self, request: HistoryRequest, now: datetime) -> None:
        if (
            self.request_sha256 != request.sha256
            or not self.collection
            or not self.storage
            or self.expires_at <= now
            or (self.retention_until is not None and self.retention_until <= now)
            or request.window_end > now
        ):
            raise ValueError("Current exact history authority is unavailable.")


class HistoryDeal(Closed):
    price: ItadMoney
    regular: ItadMoney
    cut: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def same_currency(self) -> Self:
        if self.price.currency != self.regular.currency:
            raise ValueError("History deal mixes currencies.")
        return self


class HistoryEvent(Closed):
    timestamp: datetime
    shop: ItadNamedId
    # A null deal is retained as an unknown observation, never a zero price or
    # proof of a delisting. Other unsupported shapes fail closed.
    deal: HistoryDeal | None
    _utc = field_validator("timestamp")(utc)


class HistorySnapshot(Closed):
    version: Literal["itad-history-snapshot-v1"] = "itad-history-snapshot-v1"
    request: HistoryRequest
    use: HistoryUse
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=HISTORY_BYTES)
    # All returned events are retained, including those outside the display
    # window. Presentation selects them deterministically below.
    events: tuple[HistoryEvent, ...] = Field(max_length=HISTORY_EVENTS)
    coverage: Literal["change_log_only"] = "change_log_only"
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_scope(self) -> Self:
        self.use.authorize(self.request, self.retrieved_at)
        times = [row.timestamp for row in self.events]
        if times != sorted(set(times)):
            raise ValueError("History timestamps must be unique and increasing.")
        for row in self.events:
            if (
                row.shop.id != self.request.shop
                or not self.request.since <= row.timestamp <= self.retrieved_at
                or (
                    row.deal is not None
                    and row.deal.price.currency != self.request.currency
                )
            ):
                raise ValueError("History event does not match its bound request.")
        return self

    @property
    def baseline(self) -> HistoryEvent | None:
        return next(
            (
                row
                for row in reversed(self.events)
                if row.timestamp < self.request.window_start
            ),
            None,
        )

    @property
    def observations(self) -> tuple[HistoryEvent, ...]:
        return tuple(
            row
            for row in self.events
            if self.request.window_start <= row.timestamp <= self.request.window_end
        )

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))
