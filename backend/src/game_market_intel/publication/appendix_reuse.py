"""Reuse an exact retained evidence entry without repeating its full passage."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.commercial_layout import words

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout
    from game_market_intel.research_reports.strategy_contract import StrategyEvidence


def return_links(layout: _Layout, destination: str) -> tuple[tuple[str, str], ...]:
    """Return from a shared record to its exact strategic citation card."""
    if layout.p.strategy is None:
        return ()
    label = words(
        layout.p.report_language,
        "Return to analysis evidence",
        "返回分析证据",
        "返回分析證據",
    )
    return tuple(
        (
            label + f" [{layout.strategy_citations[row.evidence_id]}]",
            "strategy-" + row.evidence_id,
        )
        for row in layout.p.strategy.evidence
        if (
            "news-evidence-" + row.evidence_id == destination
            or row.original_fact_id == destination
        )
        and (shared := existing_evidence(layout, row)) is not None
        and shared[0] == destination
    )


def existing_evidence(layout: _Layout, row: StrategyEvidence) -> tuple[str, str] | None:
    """Keep standalone exports complete; never merge merely similar evidence."""
    if layout.p.saved_evidence_url is None:
        return None
    if layout.p.news is not None:
        for index, item in enumerate(layout.p.news.presentation.evidence, 1):
            if item.evidence == row:
                return (
                    "news-evidence-" + row.evidence_id,
                    words(
                        layout.p.report_language,
                        "Read the same retained excerpt",
                        "查看同一份已保存摘录",
                        "查看同一份已儲存摘錄",
                    )
                    + f" [N{index}]",
                )
    if (
        layout.p.strategy is None
        or row.subject_id != layout.p.strategy.scope.subjects[0].subject_id
        or row.original_sha256 != layout.p.canonical_sha256
    ):
        return None
    sources = {source.key: source for source in layout.p.sources}
    for fact in layout.p.facts:
        if (
            fact.key == row.original_fact_id
            and fact.text == row.statement
            and fact.locator == row.locator
            and sources[fact.source].url == row.source_url
        ):
            return (
                fact.key,
                words(
                    layout.p.report_language,
                    "Read the same retained source record",
                    "查看同一份已保存来源记录",
                    "查看同一份已儲存來源紀錄",
                )
                + f" [{layout.citations[fact.key]}]",
            )
    return None
