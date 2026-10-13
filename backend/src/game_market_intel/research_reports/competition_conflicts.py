"""Derived price disagreements remain explicit and obey both source permissions."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    Key,
    Wording,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.research_reports.competition_bundle import CompetitionBundle


class PriceDisagreement(Closed):
    conflict_id: Key
    subject_id: Key
    observed_at: datetime
    currency: Literal["USD"] = "USD"
    region: Literal["US"] = "US"
    platform: Literal["Windows"] = "Windows"
    shop: Literal["itad-shop-61"] = "itad-shop-61"
    quote_value: Decimal = Field(ge=0, le=10**12, allow_inf_nan=False)
    history_value: Decimal = Field(ge=0, le=10**12, allow_inf_nan=False)
    evidence_ids: tuple[Key, Key]
    history_locator: str = Field(pattern=r"^/events/[0-9]{1,3}$")
    note: Wording
    _utc = field_validator("observed_at")(utc)


NOTE = Wording(
    en="Saved quote and history observation disagree for this subject, market, "
    "shop and UTC time. Product or edition mappings may differ. Inspect both "
    "sources before using either value for comparison; no value supersedes the other.",
    zh_cn="已保存报价与历史观察在此主体、市场、商店和 UTC 时间下数值不同。"
    "商品或版本映射可能不同。比较前请核查两份来源；任何一项都不覆盖另一项。",
    zh_tw="已儲存報價與歷史觀察在此主體、市場、商店和 UTC 時間下數值不同。"
    "商品或版本對應可能不同。比較前請核查兩份來源；任何一項都不覆蓋另一項。",
)


def price_disagreements(
    bundle: CompetitionBundle, channel: Literal["model", "reader"]
) -> tuple[PriceDisagreement, ...]:
    permitted = {
        row.evidence_id
        for row in bundle.evidence
        if (
            row.model_allowed
            if channel == "model"
            else row.web_allowed and row.pdf_allowed
        )
    }
    results = []
    for history in bundle.histories:
        if history.evidence_id not in permitted:
            continue
        request = history.snapshot.request
        events = {
            row.timestamp: (index, row)
            for index, row in enumerate(history.snapshot.events)
            if request.window_start <= row.timestamp <= request.window_end
        }
        for quote in bundle.metrics:
            if (
                quote.subject_id != history.subject_id
                or quote.evidence_id not in permitted
                or quote.value is None
                or quote.currency != request.currency
                or quote.region != request.country
                or quote.platform != request.platform
                or quote.shop != "itad-shop-61"
                or quote.observed_at not in events
            ):
                continue
            index, event = events[quote.observed_at]
            if event.deal is None or event.deal.price.amount == quote.value:
                continue
            results.append(
                PriceDisagreement(
                    conflict_id="conflict-"
                    + fingerprint([quote.metric_id, history.evidence_id])[:24],
                    subject_id=quote.subject_id,
                    observed_at=quote.observed_at,
                    quote_value=quote.value,
                    history_value=event.deal.price.amount,
                    evidence_ids=(quote.evidence_id, history.evidence_id),
                    history_locator=f"/events/{index}",
                    note=NOTE,
                )
            )
    return tuple(results)
