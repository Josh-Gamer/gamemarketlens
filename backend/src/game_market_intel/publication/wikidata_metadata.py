"""Localize metadata labels only after an exact saved statement-owner match."""

from __future__ import annotations

import json

from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_wikidata_context import (
    contextual_statement,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.wikidata_game_profile import WikidataItemValue

_GROUPS = (
    (
        "wikidata.organizations",
        "Wikidata organization references — ",
        ("developers", "publishers"),
    ),
    ("wikidata.platforms", "Platform values: ", ("platforms",)),
    (
        "wikidata.taxonomy_series",
        "Wikidata taxonomy references — ",
        ("genres", "series"),
    ),
    ("wikidata.game_modes", "Game-mode values: ", ("game_modes",)),
)


def _original_items(values: tuple[WikidataItemValue, ...]) -> str:
    # Match the deterministic fact projector exactly, not an arbitrary prose prefix.
    return ", ".join(
        f"Wikidata references item "
        f"{json.dumps(row.label, ensure_ascii=False)} ({row.qid})"
        if row.label is not None
        else f"Wikidata references item {row.qid}"
        for row in values
    )


def metadata_items(
    value: JointReportExport, fact: JointFact, *, language: ReportLanguage
) -> str | None:
    projection = value.wikidata_projection
    if (
        projection is None
        or fact.stream != "wikidata"
        or fact.kind != "metadata"
        or fact.locator != "json:wikidata_game_profile_source_v1#/statement_contexts"
    ):
        return None
    fields = {
        "developers": projection.developers,
        "publishers": projection.publishers,
        "platforms": projection.platforms,
        "genres": projection.genres,
        "series": projection.series,
        "game_modes": projection.game_modes,
    }
    for owner, prefix, keys in _GROUPS:
        rows = [(key, fields[key]) for key in keys if fields[key]]
        if not rows:
            continue
        original = (
            prefix
            + "; ".join(
                (key + ": " if len(keys) > 1 else "") + _original_items(items)
                for key, items in rows
            )
            + "."
        )
        expected = contextual_statement(owner, original, projection)
        if expected == original or fact.statement != expected:
            continue
        lines = [
            evidence_text(language, key)
            + ": "
            + ", ".join(
                row.label
                if row.label is not None
                else evidence_text(language, "unresolved_item", qid=row.qid)
                for row in items
            )
            for key, items in rows
        ]
        # Conditions are not promoted to unconditional claims or moved between
        # values. Their complete saved wording remains at the fact's appendix link.
        return "\n".join((*lines, evidence_text(language, "metadata_context_note")))
    return None
