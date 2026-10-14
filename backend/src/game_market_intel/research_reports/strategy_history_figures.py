"""Validated ITAD history geometry shared by Web and formal vector PDF."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    Wording,
    fingerprint,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.sources.itad_projection import Closed


class HistoryPoint(Closed):
    """Coordinates use a zero-based1000-unit extent, not browser pixels."""

    locator: str = Field(pattern=r"^/events/[0-9]{1,3}$")
    observed_at: datetime
    value: Decimal | None
    x: int = Field(ge=0, le=1000)
    y: int | None = Field(ge=0, le=1000)
    annotate: bool
    _utc = field_validator("observed_at")(utc)


class HistoryFigure(Closed):
    version: Literal["strategy-history-figure-v1"] = "strategy-history-figure-v1"
    figure_id: Key
    subject_id: Key
    evidence_id: Key
    kind: Literal["price_history"] = "price_history"
    method: Literal["dated-change-log-points-v1"] = "dated-change-log-points-v1"
    snapshot_sha256: Hash
    window_start: datetime
    window_end: datetime
    currency: Literal["USD"] = "USD"
    shop: Literal[61] = 61
    platform: Literal["Windows"] = "Windows"
    country: Literal["US"] = "US"
    points: tuple[HistoryPoint, ...] = Field(max_length=512)
    baseline_locator: str | None = Field(pattern=r"^/events/[0-9]{1,3}$")
    baseline_observed_at: datetime | None
    baseline_value: Decimal | None
    axis_max: Decimal
    observed_minimum: Decimal | None
    observed_maximum: Decimal | None
    missing_count: int = Field(ge=0, le=512)
    title: Wording
    limitation: Wording
    dataset_sha256: Hash
    specification_sha256: Hash
    _utc = field_validator("window_start", "window_end")(utc)

    @field_validator("baseline_observed_at")
    @classmethod
    def baseline_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def geometry_identity(self) -> Self:
        if not self.window_start < self.window_end or not self.axis_max.is_finite():
            raise ValueError("Invalid history figure window or axis.")
        if self.axis_max <= 0:
            raise ValueError("History axis must include a positive extent.")
        if len({row.locator for row in self.points}) != len(self.points):
            raise ValueError("Duplicate history event locator.")
        times = [row.observed_at for row in self.points]
        if times != sorted(set(times)) or any(
            not self.window_start <= time <= self.window_end for time in times
        ):
            raise ValueError("History figure has unordered or out-of-window points.")
        for point in self.points:
            if point.x != _time_position(
                point.observed_at, self.window_start, self.window_end
            ) or point.y != (
                None if point.value is None else _position(point.value, self.axis_max)
            ):
                raise ValueError("History geometry differs from retained values.")
        values = [point.value for point in self.points if point.value is not None]
        if (
            self.observed_minimum != (min(values) if values else None)
            or self.observed_maximum != (max(values) if values else None)
            or self.missing_count != sum(point.value is None for point in self.points)
            or any(value < 0 or value > self.axis_max for value in values)
            or (self.baseline_locator is None) != (self.baseline_observed_at is None)
            or (
                self.baseline_observed_at is not None
                and self.baseline_observed_at >= self.window_start
            )
            or (self.baseline_locator is None and self.baseline_value is not None)
            or (
                self.baseline_value is not None
                and (
                    not self.baseline_value.is_finite()
                    or not 0 <= self.baseline_value <= 10**9
                )
            )
            or sum(point.annotate for point in self.points) > 12
            or any(point.value is None and point.annotate for point in self.points)
        ):
            raise ValueError("History summary or baseline differs from the data.")
        if self.dataset_sha256 != fingerprint(self.dataset()):
            raise ValueError("History dataset fingerprint mismatch.")
        if self.specification_sha256 != fingerprint(
            self.model_dump(mode="json", exclude={"specification_sha256"})
        ):
            raise ValueError("History specification fingerprint mismatch.")
        return self

    def dataset(self) -> dict[str, object]:
        return {
            "snapshot_sha256": self.snapshot_sha256,
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "points": [
                {
                    "locator": row.locator,
                    "observed_at": row.observed_at.isoformat(),
                    "value": str(row.value) if row.value is not None else None,
                }
                for row in self.points
            ],
            "baseline_locator": self.baseline_locator,
            "baseline_observed_at": (
                self.baseline_observed_at.isoformat()
                if self.baseline_observed_at is not None
                else None
            ),
            "baseline_value": (
                str(self.baseline_value) if self.baseline_value is not None else None
            ),
        }


def _position(value: Decimal, maximum: Decimal) -> int:
    if not value.is_finite() or not 0 <= value <= maximum:
        raise ValueError("History value is not finite or exceeds its axis.")
    with localcontext() as context:
        context.prec = 40
        return int(
            (value / maximum * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )


def _time_position(value: datetime, start: datetime, end: datetime) -> int:
    # Exact microseconds rather than float total_seconds().
    def micros(delta: timedelta) -> int:
        return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds

    return _position(Decimal(micros(value - start)), Decimal(micros(end - start)))


def history_figure(
    snapshot: HistorySnapshot,
    *,
    subject_id: str,
    evidence_id: str,
    now: datetime,
) -> HistoryFigure | None:
    """Price changes do not prove daily availability, so this version has no edges.

    All in-window events are plotted, including explicit null observations in
    the data table. Dense numeric annotations are bounded independently; their
    omission never removes a point or invents a continuous interval.
    """
    utc(now)
    if now < snapshot.retrieved_at or (
        snapshot.use.retention_until is not None and now >= snapshot.use.retention_until
    ):
        raise ValueError("History retention is unavailable.")
    if not snapshot.use.display or not snapshot.use.export:
        return None
    request = snapshot.request
    observations = snapshot.observations
    values = [row.deal.price.amount for row in observations if row.deal is not None]
    maximum = max(values) if values and max(values) > 0 else Decimal(1)
    with localcontext() as context:
        context.prec = 40
        maximum = (maximum * Decimal("1.1")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ) or Decimal("0.01")
        # A source's sub-cent amount must never be rounded below its data.
        maximum = max(maximum, max(values, default=Decimal(0)))
    indices = [
        i
        for i, event in enumerate(snapshot.events)
        if request.window_start <= event.timestamp <= request.window_end
    ]
    known = [i for i in indices if snapshot.events[i].deal is not None]
    annotated = {
        known[i] for i in range(0, len(known), max(1, (len(known) + 11) // 12))
    }
    points = tuple(
        HistoryPoint(
            locator=f"/events/{i}",
            observed_at=event.timestamp,
            value=event.deal.price.amount if event.deal is not None else None,
            x=_time_position(event.timestamp, request.window_start, request.window_end),
            y=_position(event.deal.price.amount, maximum)
            if event.deal is not None
            else None,
            annotate=i in annotated,
        )
        for i in indices
        for event in (snapshot.events[i],)
    )
    baseline = snapshot.baseline
    data = {
        "figure_id": f"history-{subject_id}",
        "subject_id": subject_id,
        "evidence_id": evidence_id,
        "snapshot_sha256": snapshot.sha256,
        "window_start": request.window_start,
        "window_end": request.window_end,
        "points": points,
        "baseline_locator": (
            f"/events/{snapshot.events.index(baseline)}"
            if baseline is not None
            else None
        ),
        "baseline_observed_at": baseline.timestamp if baseline is not None else None,
        "baseline_value": baseline.deal.price.amount
        if baseline is not None and baseline.deal is not None
        else None,
        "axis_max": maximum,
        "observed_minimum": min(values) if values else None,
        "observed_maximum": max(values) if values else None,
        "missing_count": sum(row.deal is None for row in observations),
        "title": Wording(
            en="Observed price changes",
            zh_cn="已观察的价格变化",
            zh_tw="已觀察的價格變化",
        ),
        "limitation": Wording(
            en="Change-log observations, not daily availability. No interpolation, "
            "endpoint extension or time-weighted mean. "
            "A preceding observation is separate from this window.",
            zh_cn="价格变化日志并不证明每日可购。无插值、端点延长或时间加权均价；窗口前观察单独列示。",
            zh_tw="價格變化日誌並不證明每日可購。無插值、端點延長或時間加權均價；視窗前觀察單獨列示。",
        ),
    }
    # Construction stays inside this deterministic owner; the public model
    # immediately validates every coordinate, summary and both fingerprints.
    provisional = HistoryFigure.model_construct(
        _fields_set=None, **data, dataset_sha256="0" * 64, specification_sha256="0" * 64
    )
    dataset_hash = fingerprint(provisional.dataset())
    payload = {
        **provisional.model_dump(mode="json", exclude={"specification_sha256"}),
        "dataset_sha256": dataset_hash,
    }
    return HistoryFigure.model_validate(
        {
            **data,
            "dataset_sha256": dataset_hash,
            "specification_sha256": fingerprint(payload),
        }
    )
