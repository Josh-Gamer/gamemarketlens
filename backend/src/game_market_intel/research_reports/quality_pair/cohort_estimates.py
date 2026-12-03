"""Make separately reviewable sales and playtime passages from one saved finding."""

from typing import Literal

from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_contract import (
    StrategyEvidence,
    fingerprint,
)
from game_market_intel.sources.gamalytic_detail import GamalyticEstimate

from .content import Row
from .core import encoded
from .editions import LOCALE
from .saved_estimate import FINDING

# Each paragraph retains one of the two original supporting records.
_PARTS = {
    "copiesSold": ("f-estimated-steam-copies", "opportunities_and_risks"),
    "avgPlaytime": (
        "f-estimated-steam-playtime",
        "core_experience_and_differentiation",
    ),
}
_LIMITS = (
    "Gamalytic gives no data cutoff or geographic coverage. The retrieval date only "
    "records when the data was collected.",
    "Gamalytic 未提供统计截止日期和地域范围。抓取日期仅记录何时取得数据。",
    "Gamalytic 未提供統計截止日期及地理範圍。擷取日期僅記錄何時取得資料。",
)


class _Statement(GamalyticEstimate):
    basis: Literal["supplier_estimate"]
    unit: Literal["copies", "hours"]
    platform: Literal["Steam"]
    provider_as_of: Literal["not_supplied"]
    geographic_coverage: Literal["not_supplied"]


def _readings(metric: _Statement) -> dict[str, str]:
    if metric.field == "copiesSold":
        amount = format(metric.value, ",f")
        body = (
            f"Gamalytic estimates that {amount} copies were sold directly on Steam. "
            "This unaudited figure gives a rough indication of scale and cannot "
            "establish sales performance on its own.",
            f"据 Gamalytic 估算，该游戏在 Steam 商店直接售出 {amount} 份。"
            "该估算未经审计，仅反映大致销量规模，单凭此数无法评价销售表现。",
            f"據 Gamalytic 估算，該遊戲在 Steam 商店直接售出 {amount} 份。"
            "此估算未經審計，僅反映大致銷量規模，單憑此數無法評估銷售表現。",
        )
    else:
        amount = format(metric.value, ".2f")
        body = (
            f"Gamalytic estimates average playtime on Steam at about {amount} hours. "
            "This average gives a rough indication of time spent. It cannot measure "
            "completion time, content volume or player retention.",
            f"据 Gamalytic 估算，Steam 版的平均游玩时长约为 {amount} 小时。"
            "这个均值反映玩家的大致时间投入，无法衡量通关时长、内容量或玩家留存。",
            f"據 Gamalytic 估算，Steam 版的平均遊玩時長約為 {amount} 小時。"
            "這個平均值反映玩家大致投入的時間，無法衡量通關時間、內容量或玩家留存。",
        )
    return {
        lang: text + (" " if lang == "en" else "") + limit
        for lang, text, limit in zip(LOCALE, body, _LIMITS, strict=True)
    }


def _saved_metric(source: StrategyEvidence) -> _Statement:
    metric = _Statement.model_validate_json(source.statement)
    if metric.field not in _PARTS:
        raise ValueError("Unexpected commercial field for this finding.")
    digest = fingerprint([source.original_sha256, metric.field])
    if (
        source.evidence_id != "e-gamalytic-" + digest[:24]
        or source.time_basis != "retrieved_snapshot"
        or source.subject_id != "subject-0"
        or source.attribution != "Gamalytic"
        or source.nature != "supplier_estimate"
        or source.reading_extent != "retained_fact"
        or not (source.model_allowed and source.web_allowed and source.pdf_allowed)
        or source.section != _PARTS[metric.field][1]
        or source.locator != metric.locator
        or source.original_fact_id != "gamalytic-" + metric.field.lower()
        or metric.qualified_unit != metric.unit
    ):
        raise ValueError("Commercial passage does not match its saved evidence.")
    return metric


def exact_estimate_text(source: StrategyEvidence, language: ReportLanguage) -> str:
    """Localized source card with the unrounded amount and its original field."""
    metric = _saved_metric(source)
    amount = format(metric.value, "f")
    if metric.field == "copiesSold":
        labels = (
            f"Gamalytic estimates direct Steam sales of {amount} copies "
            f"({source.locator}).",
            f"Gamalytic 估算 Steam 商店直接销量为 {amount} 份（{source.locator}）。",
            f"Gamalytic 估算 Steam 商店直接銷量為 {amount} 份（{source.locator}）。",
        )
    else:
        labels = (
            f"Gamalytic estimates average Steam playtime at {amount} hours "
            f"({source.locator}).",
            f"Gamalytic 估算 Steam 平均游玩时长为 {amount} 小时（{source.locator}）。",
            f"Gamalytic 估算 Steam 平均遊玩時長為 {amount} 小時（{source.locator}）。",
        )
    index = tuple(LOCALE).index(language)
    return labels[index] + (" " if language == "en" else "") + _LIMITS[index]


def split_estimates(units: Row, readings: Row, evidence: Row) -> tuple[str, ...]:
    """Split the candidate copy only after both common source records agree."""
    parent = units.get(FINDING)
    if parent is None:
        return ()
    refs = parent["support"]
    if (
        len(set(refs)) != 2
        or len(refs) != 2
        or parent["contrary"]
        or parent["subject_ids"] != ["subject-0"]
    ):
        raise ValueError("Commercial finding needs two supporting target estimates.")
    children: Row = {}
    wording: Row = {}
    records = set()
    for ref in refs:
        source = StrategyEvidence.model_validate_json(encoded(evidence[ref]))
        metric = _saved_metric(source)
        key, section = _PARTS[metric.field]
        if source.evidence_id != ref or key in units or key in children:
            raise ValueError("Commercial passage does not match its saved evidence.")
        records.add((source.source_id, source.source_url, source.original_sha256))
        wording[key] = _readings(metric)
        children[key] = dict(
            unit_id=key,
            parent_unit_id=FINDING,
            section=section,
            classification="observation",
            draft=wording[key]["en"],
            subject_ids=[source.subject_id],
            support=[ref],
            contrary=[],
            source_credits={},
        )
    if len(records) != 1:
        raise ValueError("Commercial estimates belong to different saved snapshots.")
    # Keep the complete finding (including its rationale) eligible for every review.
    units.update(children)
    readings.update(wording)
    return tuple(key for key, _ in _PARTS.values())
