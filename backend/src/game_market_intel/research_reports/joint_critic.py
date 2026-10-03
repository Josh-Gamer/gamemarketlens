"""Joint critic selections reference the existing entry facts, with exact originals."""

from __future__ import annotations

import json
from typing import Self

from pydantic import model_validator

from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.opencritic_evidence import (
    CriticSelection,
    quote_candidates,
    quote_id,
    validate_selection,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    _table_cell_literal,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.opencritic_critic import OpenCriticSnapshot


def entry_json(snapshot: OpenCriticSnapshot, ordinal: int) -> str:
    return json.dumps(
        snapshot.reviews[ordinal].model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _entry_quote_ids(
    snapshot: OpenCriticSnapshot, facts: tuple[JointFact, ...]
) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for fact in facts:
        if fact.kind != "critic_entry":
            continue
        for ordinal in range(len(snapshot.reviews)):
            if fact.locator == f"/reviews/{ordinal}":
                if fact.statement != entry_json(snapshot, ordinal):
                    raise ValueError("Critic original was changed.")
                mapped[fact.fact_id] = quote_id(snapshot, ordinal)
                break
        else:
            raise ValueError("Critic entry has no original.")
    return mapped


def joint_critic_candidates(
    snapshot: OpenCriticSnapshot, facts: tuple[JointFact, ...]
) -> dict[str, tuple[str, ...]]:
    """Expose exactly the validator's eligible IDs and supplier score bands."""
    mapped = _entry_quote_ids(snapshot, facts)
    candidates = quote_candidates(snapshot)
    return {
        band: tuple(
            key
            for key, quote in mapped.items()
            if quote in candidates and snapshot.reviews[candidates[quote]].band == band
        )
        for band in ("high", "low")
    }


class JointCriticEvidence(Closed):
    projection: OpenCriticSnapshot
    selection: CriticSelection

    @model_validator(mode="after")
    def bounded_ids(self) -> Self:
        ids = (*self.selection.high, *self.selection.low)
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate joint critic selection.")
        if any(not key.startswith("fact-") for key in ids):
            raise ValueError("Joint critic selections must reference joint facts.")
        return self

    def validate_facts(self, facts: tuple[JointFact, ...]) -> None:
        mapped = _entry_quote_ids(self.projection, facts)
        selection = self.selection
        try:
            old_ids = CriticSelection(
                high=tuple(mapped[key] for key in selection.high),
                low=tuple(mapped[key] for key in selection.low),
                opinion=selection.opinion,
                opinion_fact_ids=tuple(
                    mapped[key] for key in selection.opinion_fact_ids
                ),
            )
        except KeyError:
            raise ValueError("Critic selection has no retained entry.") from None
        validate_selection(old_ids, self.projection)


def render_joint_critic(
    evidence: JointCriticEvidence,
    facts: tuple[JointFact, ...],
) -> str:
    evidence.validate_facts(facts)
    entries = {fact.fact_id: fact for fact in facts if fact.kind == "critic_entry"}
    snapshot = evidence.projection

    def metric(value: object | None) -> str:
        return "Unknown" if value is None else str(value)

    lines = [
        "High/low are score order, not sentiment. These are professional critics, "
        "not Steam players. Metrics are mixed-platform aggregates.",
        f"Top Critic Average / 100: {metric(snapshot.top_critic_average)}; "
        "all numeric review average / 100: "
        f"{metric(snapshot.all_numeric_review_average)}; "
        "critics recommend percent: "
        f"{metric(snapshot.critics_recommend_percent)}.",
        f"All / Top Critic reviews: {metric(snapshot.all_review_count)} / "
        f"{metric(snapshot.top_critic_review_count)}. "
        "Numeric-score and recommendation denominators are unknown.",
        f"Retrieved: {snapshot.retrieved_at.isoformat()}; supplier update: "
        f"{snapshot.provider_updated_at or 'Unknown'}.",
        f"Returned / retained / excluded entries: {snapshot.returned_review_count}"
        f" / {len(snapshot.reviews)} / {snapshot.excluded_review_count}. "
        "First score-descending and score-ascending pages only; one per outlet. "
        "This is not a representative sample and no full article was read.",
        "Limitation: " + _table_cell_literal(snapshot.limitation or "None supplied"),
        "",
    ]
    for band, ids in (
        ("High score excerpts", evidence.selection.high),
        ("Low score excerpts", evidence.selection.low),
    ):
        lines.extend(["### " + band, ""])
        if not ids:
            lines.extend(["No eligible excerpt retained for this band.", ""])
        for key in ids:
            ordinal = int(entries[key].locator.removeprefix("/reviews/"))
            row = evidence.projection.reviews[ordinal]
            lines.extend(
                [
                    "**" + _table_cell_literal(row.outlet_name) + "**",
                    "",
                    "> " + _table_cell_literal(row.snippet or ""),
                    "",
                    f"Normalized score: {metric(row.normalized_score)} / 100; original "
                    f"numeric verdict: {metric(row.original_numeric_score)} "
                    + _table_cell_literal(
                        row.score_format_short_name
                        or row.score_format_name
                        or "scale unknown"
                    )
                    + ".",
                    f"Date: {row.published_date or 'Unknown'}; platforms: "
                    + _table_cell_literal(", ".join(row.platforms or ()) or "Unknown"),
                    f"Source fact: {key}; [original review](<{row.external_url}>)",
                    "",
                ]
            )
    if evidence.selection.opinion:
        lines.extend(
            [
                "Agent opinion based only on the selected excerpts: "
                + _table_cell_literal(evidence.selection.opinion),
                "Supporting facts: " + ", ".join(evidence.selection.opinion_fact_ids),
                "",
            ]
        )
    return "\n".join(lines)
