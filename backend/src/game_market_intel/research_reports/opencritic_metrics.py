"""Deterministic provider metric facts; review counts never replace denominators."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from typing import Literal

from pydantic import Field

from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.opencritic_critic import OpenCriticSnapshot

type MetricName = Literal[
    "top_critic_average",
    "all_numeric_review_average",
    "critics_recommend_percent",
    "all_review_count",
    "top_critic_review_count",
]
METRICS: dict[MetricName, tuple[str, str, str]] = {
    "top_critic_average": (
        "/topCriticScore",
        "OpenCritic Top Critic Average",
        "0–100; numeric denominator unknown",
    ),
    "all_numeric_review_average": (
        "/averageScore",
        "OpenCritic all numeric review average",
        "0–100; numeric denominator unknown",
    ),
    "critics_recommend_percent": (
        "/percentRecommended",
        "OpenCritic critics recommend",
        "percent; denominator unknown",
    ),
    "all_review_count": (
        "/numReviews",
        "OpenCritic all critic review count",
        "reviews",
    ),
    "top_critic_review_count": (
        "/numTopCriticReviews",
        "OpenCritic Top Critic review count",
        "reviews",
    ),
}


class CriticMetricFact(Closed):
    fact_id: str = Field(pattern=r"^critic-fact-[0-9a-f]{12}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    classification: Literal["provider_metric"] = "provider_metric"
    field: MetricName
    provider_pointer: str
    value: Decimal | int
    label: str
    unit_and_denominator: str


def metric_facts(
    snapshot: OpenCriticSnapshot,
    source_id: str,
) -> tuple[CriticMetricFact, ...]:
    facts = []
    for field, (pointer, label, unit) in METRICS.items():
        value = getattr(snapshot, field)
        if value is None:
            continue
        suffix = hashlib.sha256(
            (source_id + field + str(value)).encode("utf-8")
        ).hexdigest()[:12]
        facts.append(
            CriticMetricFact(
                fact_id="critic-fact-" + suffix,
                source_id=source_id,
                field=field,
                provider_pointer=pointer,
                value=value,
                label=label,
                unit_and_denominator=unit,
            )
        )
    return tuple(facts)
