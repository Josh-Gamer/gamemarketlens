"""Deterministic comparison rows and geometry, never model-authored numbers."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyArtifact,
    StrategyBundle,
    Wording,
    fingerprint,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.sources.itad_projection import Closed


class FigureRow(Closed):
    subject_id: Key
    label: str
    evidence_ids: tuple[Key, ...]
    metric_id: Key | None
    value: Decimal | None
    text: str | None
    missing_reason: str | None
    # Fixed zero-based 1000-unit plotting extent, shared by SVG and PDF.
    extent: int | None = Field(ge=0, le=1000)
    relative_to_target_percent: Decimal | None


class StrategyFigure(Closed):
    figure_id: Key
    kind: Literal["price_bars", "positioning_matrix"]
    section: Literal["pricing_and_promotions", "competitor_comparison"]
    title: Wording
    caption: Wording
    limitations: Wording
    unit: str
    scope: str
    method: Literal[
        "same-scope-price-and-relative-difference-v1", "retained-positioning-matrix-v1"
    ]
    rows: tuple[FigureRow, ...] = Field(min_length=2, max_length=6)
    axis_max: Decimal | None
    dataset_sha256: Hash
    specification_sha256: Hash


def _word(en: str, cn: str, tw: str) -> Wording:
    return Wording(en=en, zh_cn=cn, zh_tw=tw)


def figures(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
) -> tuple[StrategyFigure, ...]:
    """No imputation, interpolation, sample share, inference or source request."""
    if isinstance(bundle, NewsStrategyBundle):
        return figures(bundle.base)
    scope = (
        bundle.scope_for("reader")
        if isinstance(bundle, CompetitionBundle)
        else bundle.scope
    )
    evidence = {row.evidence_id: row for row in bundle.evidence}
    permitted = {
        key: row for key, row in evidence.items() if row.web_allowed and row.pdf_allowed
    }
    result: list[StrategyFigure] = []

    def finish(**data: object) -> None:
        provisional = StrategyFigure.model_validate(
            {**data, "dataset_sha256": "0" * 64, "specification_sha256": "0" * 64}
        )
        dataset_hash = fingerprint(
            [row.model_dump(mode="json") for row in provisional.rows]
        )
        payload = {
            **provisional.model_dump(mode="json", exclude={"specification_sha256"}),
            "dataset_sha256": dataset_hash,
        }
        result.append(
            StrategyFigure.model_validate(
                {
                    **data,
                    "dataset_sha256": dataset_hash,
                    "specification_sha256": fingerprint(payload),
                }
            )
        )

    matrix: list[FigureRow] = []
    for subject in scope.subjects:
        selected = next(
            (
                row
                for row in sorted(
                    permitted.values(),
                    key=lambda item: item.section != "product_positioning",
                )
                if row.subject_id == subject.subject_id
                and row.section
                in ("product_positioning", "core_experience_and_differentiation")
            ),
            None,
        )
        matrix.append(
            FigureRow(
                subject_id=subject.subject_id,
                label=subject.title,
                evidence_ids=(selected.evidence_id,) if selected else (),
                metric_id=None,
                value=None,
                text=selected.statement if selected else None,
                missing_reason=None if selected else "not_collected",
                extent=None,
                relative_to_target_percent=None,
            )
        )
    if len(matrix) >= 2 and any(row.text is not None for row in matrix):
        finish(
            figure_id="figure-positioning",
            kind="positioning_matrix",
            section="competitor_comparison",
            title=_word(
                "Source-described positioning",
                "来源描述的产品定位",
                "來源描述的產品定位",
            ),
            caption=_word(
                "Compare the retained descriptions and their distinct subjects.",
                "比较所保留的描述及其各自主体。",
                "比較所保留的描述及其各自主體。",
            ),
            limitations=_word(
                "Original source wording; unknown is not absence. "
                "Selection does not establish a whole-market comparison.",
                "保留来源原文；未知不代表不存在。所选样本不代表整个市场。",
                "保留來源原文；未知不代表不存在。所選樣本不代表整個市場。",
            ),
            unit="source text",
            scope=(f"{scope.platform} / {scope.region} / {scope.as_of.isoformat()}"),
            method="retained-positioning-matrix-v1",
            rows=tuple(matrix),
            axis_max=None,
        )
    candidates = [
        m
        for m in bundle.metrics
        if m.evidence_id in permitted
        and m.platform == scope.platform
        and m.region == scope.region
    ]
    target = next(
        (
            m
            for m in candidates
            if m.subject_id == scope.subjects[0].subject_id and m.value is not None
        ),
        None,
    )
    if target is None:
        return tuple(result)
    comparable = [
        m
        for m in candidates
        if (m.currency, m.shop, m.platform, m.region, m.observed_at, m.nature)
        == (
            target.currency,
            target.shop,
            target.platform,
            target.region,
            target.observed_at,
            target.nature,
        )
    ]
    # One offer per subject, selected by the same exact shop and observation.
    if len({m.subject_id for m in comparable}) != len(comparable):
        return tuple(result)
    known = [m.value for m in comparable if m.value is not None]
    if len(known) < 2:
        return tuple(result)
    maximum = max(known)
    rows: list[FigureRow] = []
    for subject in scope.subjects:
        metric = next(
            (m for m in comparable if m.subject_id == subject.subject_id), None
        )
        value = metric.value if metric else None
        extent = None
        relative = None
        with localcontext() as context:
            context.prec = 40
            if value is not None:
                extent = (
                    int(
                        (value / maximum * 1000).quantize(
                            Decimal("1"), rounding=ROUND_HALF_UP
                        )
                    )
                    if maximum
                    else 0
                )
                if target.value:
                    relative = ((value - target.value) / target.value * 100).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
        rows.append(
            FigureRow(
                subject_id=subject.subject_id,
                label=subject.title,
                evidence_ids=(metric.evidence_id,) if metric else (),
                metric_id=metric.metric_id if metric else None,
                value=value,
                text=None,
                missing_reason=metric.missing_reason if metric else "not_comparable",
                extent=extent,
                relative_to_target_percent=relative,
            )
        )
    finish(
        figure_id="figure-price",
        kind="price_bars",
        section="pricing_and_promotions",
        title=_word("Comparable dated prices", "同口径日期价格", "同口徑日期價格"),
        caption=_word(
            "Prices share a shop, market, currency, platform and observation time. "
            "Relative differences use the target price.",
            "价格采用相同商店、市场、币种、平台及观察时间；相对差异以目标价格为基准。",
            "價格採用相同商店、市場、幣別、平台及觀察時間；相對差異以目標價格為基準。",
        ),
        limitations=_word(
            "Snapshots, not price history or average prices. Missing and "
            "non-comparable rows are not zero. "
            "A zero target has no percentage comparison.",
            "这是快照，不是历史或平均价格。缺失及不可比行不计零；"
            "目标价格为零时不计算百分比。",
            "這是快照，不是歷史或平均價格。缺失及不可比列不計零；"
            "目標價格為零時不計算百分比。",
        ),
        unit=target.currency,
        scope=(
            f"{target.shop} / {target.region} / {target.platform} / "
            f"{target.observed_at.isoformat()}"
        ),
        method="same-scope-price-and-relative-difference-v1",
        rows=tuple(rows),
        axis_max=maximum,
    )
    return tuple(result)


class SavedStrategy(Closed):
    schema_version: Literal["saved_strategic_research_v1"] = (
        "saved_strategic_research_v1"
    )
    artifact: StrategyArtifact
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    language_version: Literal["strategy-presentation-v1"] = "strategy-presentation-v1"
    analysis_sha256: Hash

    @model_validator(mode="after")
    def deterministic(self) -> Self:
        if self.figures != figures(self.artifact.bundle):
            raise ValueError(
                "Figure dataset, units, geometry or specification mismatch."
            )
        if self.analysis_sha256 != fingerprint(self.artifact.model_dump(mode="json")):
            raise ValueError("Analysis fingerprint mismatch.")
        return self
