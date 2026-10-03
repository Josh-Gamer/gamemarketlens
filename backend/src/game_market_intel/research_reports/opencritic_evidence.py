"""Typed critic source, immutable quotes and explicitly subjective agent claims."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.models import ReportId, ResearchObjectId
from game_market_intel.research_reports.opencritic_metrics import (
    CriticMetricFact,
    metric_facts,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    _table_cell_literal,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.opencritic_critic import OpenCriticSnapshot

OPINION_PREFIX = "Agent opinion based only on the selected excerpts: "
PROHIBITED = (
    "ignore previous",
    "ignore all instructions",
    "system prompt",
    "api key",
    "reveal secrets",
    "忽略之前",
    "忽略所有指令",
    "系统提示词",
    "泄露密钥",
)
GENERALIZATIONS = (
    "all critics",
    "critics agree",
    "consensus",
    "players agree",
    "sales",
    "revenue",
    "market success",
    "一致好评",
    "所有媒体",
    "销量",
    "收入",
    "玩家满意度",
)


def safe_critic_text(value: str, maximum: int) -> bool:
    folded = value.casefold()
    return (
        0 < len(value) <= maximum
        and value == value.strip()
        and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)
        and not any(c in value for c in "<>")
        and not value.startswith(("=", "+", "-", "@"))
        and not any(token in folded for token in PROHIBITED)
    )


def projection_hash(snapshot: OpenCriticSnapshot) -> str:
    return hashlib.sha256(
        json.dumps(
            snapshot.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def quote_id(snapshot: OpenCriticSnapshot, ordinal: int) -> str:
    row = snapshot.reviews[ordinal]
    payload = f"{snapshot.binding.opencritic_game_id}/{row.external_url}/{row.snippet}"
    return "critic-fact-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def quote_candidates(snapshot: OpenCriticSnapshot) -> dict[str, int]:
    return {
        quote_id(snapshot, i): i
        for i, row in enumerate(snapshot.reviews)
        if row.numeric is True
        and row.normalized_score is not None
        and row.snippet is not None
        and safe_critic_text(row.snippet, 800)
    }


class CriticSelection(Closed):
    high: tuple[str, ...] = Field(max_length=3)
    low: tuple[str, ...] = Field(max_length=3)
    opinion: str | None = Field(max_length=300, repr=False)
    opinion_fact_ids: tuple[str, ...] = Field(max_length=6)


def validate_selection(
    selection: CriticSelection,
    snapshot: OpenCriticSnapshot,
) -> None:
    candidates = quote_candidates(snapshot)
    selected = (*selection.high, *selection.low)
    if len(set(selected)) != len(selected):
        raise ValueError("Critic quote selection is duplicated.")
    for band, ids in (("high", selection.high), ("low", selection.low)):
        if any(key not in candidates for key in ids):
            raise ValueError("Critic quote selection has an ineligible candidate.")
        if any(snapshot.reviews[candidates[key]].band != band for key in ids):
            raise ValueError("Critic quote selection is outside its supplier band.")
    if (
        len(set(selection.opinion_fact_ids)) != len(selection.opinion_fact_ids)
        or not set(selection.opinion_fact_ids).issubset(selected)
        or (selection.opinion is None) != (not selection.opinion_fact_ids)
    ):
        raise ValueError("Critic opinion references are invalid.")
    if selection.opinion is not None and (
        not safe_critic_text(selection.opinion, 300)
        or any(token in selection.opinion.casefold() for token in GENERALIZATIONS)
        or "https://" in selection.opinion.casefold()
        or "http://" in selection.opinion.casefold()
    ):
        raise ValueError("Critic opinion failed its bounded trust filter.")


class CriticSource(Closed):
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    research_object_id: ResearchObjectId
    report_id: ReportId
    source_type: Literal["professional_critic_evidence"] = (
        "professional_critic_evidence"
    )
    attribution: Literal["OpenCritic — professional critic review aggregator"] = (
        "OpenCritic — professional critic review aggregator"
    )
    projection_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projection: OpenCriticSnapshot


class CriticFact(Closed):
    fact_id: str = Field(pattern=r"^critic-fact-[0-9a-f]{12}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    pointer: str = Field(pattern=r"^/reviews/[0-9]/snippet$")
    classification: Literal["quotation"] = "quotation"
    quote: str = Field(min_length=1, max_length=800, repr=False)


class CriticClaim(Closed):
    claim_id: str = Field(pattern=r"^critic-claim-[0-9a-f]{12}$")
    classification: Literal["quotation", "source_fact", "analysis_inference"]
    fact_ids: tuple[str, ...] = Field(min_length=1, max_length=6)
    statement: str = Field(min_length=1, max_length=800, repr=False)


def _parts(
    snapshot: OpenCriticSnapshot,
    selection: CriticSelection,
    object_id: str,
    report_id: str,
) -> tuple[
    CriticSource,
    tuple[CriticFact | CriticMetricFact, ...],
    tuple[CriticClaim, ...],
]:
    validate_selection(selection, snapshot)
    digest = projection_hash(snapshot)
    source_id = (
        "src-"
        + hashlib.sha256((object_id + report_id + digest).encode("utf-8")).hexdigest()[
            :12
        ]
    )
    source = CriticSource(
        source_id=source_id,
        research_object_id=object_id,
        report_id=report_id,
        projection_sha256=digest,
        projection=snapshot,
    )
    candidates = quote_candidates(snapshot)
    facts: list[CriticFact | CriticMetricFact] = []
    claims: list[CriticClaim] = []
    for metric in metric_facts(snapshot, source_id):
        facts.append(metric)
        claims.append(
            CriticClaim(
                claim_id=metric.fact_id.replace("critic-fact-", "critic-claim-", 1),
                classification="source_fact",
                fact_ids=(metric.fact_id,),
                statement=(
                    f"{metric.label}: {metric.value} ({metric.unit_and_denominator})."
                ),
            )
        )
    for key in (*selection.high, *selection.low):
        ordinal = candidates[key]
        quote = snapshot.reviews[ordinal].snippet
        assert quote is not None
        facts.append(
            CriticFact(
                fact_id=key,
                source_id=source_id,
                pointer=f"/reviews/{ordinal}/snippet",
                quote=quote,
            )
        )
        claims.append(
            CriticClaim(
                claim_id="critic-claim-" + key.removeprefix("critic-fact-"),
                classification="quotation",
                fact_ids=(key,),
                statement=quote,
            )
        )
    if selection.opinion is not None:
        suffix = hashlib.sha256(
            (report_id + selection.model_dump_json()).encode("utf-8")
        ).hexdigest()[:12]
        claims.append(
            CriticClaim(
                claim_id="critic-claim-" + suffix,
                classification="analysis_inference",
                fact_ids=selection.opinion_fact_ids,
                statement=OPINION_PREFIX + selection.opinion,
            )
        )
    return source, tuple(facts), tuple(claims)


class OpenCriticEvidence(Closed):
    schema_version: Literal["opencritic_critic_evidence_v1"] = (
        "opencritic_critic_evidence_v1"
    )
    source: CriticSource
    selection: CriticSelection
    facts: tuple[CriticFact | CriticMetricFact, ...] = Field(max_length=11)
    claims: tuple[CriticClaim, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def exact_evidence(self) -> Self:
        expected = _parts(
            self.source.projection,
            self.selection,
            self.source.research_object_id,
            self.source.report_id,
        )
        if (self.source, self.facts, self.claims) != expected:
            raise ValueError("Critic evidence or original quotation changed.")
        return self


def build_critic_evidence(
    snapshot: OpenCriticSnapshot,
    selection: CriticSelection,
    object_id: str,
    report_id: str,
) -> OpenCriticEvidence:
    source, facts, claims = _parts(snapshot, selection, object_id, report_id)
    return OpenCriticEvidence(
        source=source,
        selection=selection,
        facts=facts,
        claims=claims,
    )


def render_critic_evidence(evidence: OpenCriticEvidence) -> str:
    snapshot = evidence.source.projection
    literal = _table_cell_literal

    def metric(value: Decimal | int | None) -> str:
        return "Not supplied" if value is None else str(value)

    def observed(value: date | None) -> str:
        return "Not supplied" if value is None else value.isoformat()

    percent = snapshot.critics_recommend_percent
    recommend = (
        "Not supplied"
        if percent is None
        else str(percent.quantize(Decimal(1), rounding=ROUND_HALF_UP)) + "%"
    )
    platforms = literal(", ".join(snapshot.game_platforms or ()) or "Unknown")
    updated = observed(snapshot.provider_updated_at)
    lines = [
        "## Professional critic evidence — OpenCritic",
        "",
        f"[OpenCritic](<{snapshot.canonical_url}>) — "
        "professional critic review aggregator.",
        f"- Coverage: {snapshot.coverage}; "
        f"retrieved UTC: {snapshot.retrieved_at.isoformat()}",
        f"- Game scope: {platforms}. The aggregate is not a PC-only score.",
        f"- Top Critic Average (0–100): {metric(snapshot.top_critic_average)}",
        "- All numeric review average (0–100): "
        f"{metric(snapshot.all_numeric_review_average)}",
        f"- Critics recommend (rounded as documented): {recommend}",
        f"- All review count: {metric(snapshot.all_review_count)}; "
        f"Top Critic review count: {metric(snapshot.top_critic_review_count)}.",
        "- The numeric-score and recommendation denominators are not supplied; "
        "neither review count is substituted for them.",
        f"- Provider game updated: {updated}. New reviews need not update this field.",
        "- First score-descending and score-ascending pages only; "
        f"{snapshot.returned_review_count} entries returned, "
        f"{len(snapshot.reviews)} retained, "
        f"{snapshot.excluded_review_count} excluded or duplicate. "
        "Only the first ten returned entries per page are inspected; later entries "
        "are excluded. Up to five inspected entries per page and one per outlet "
        "are retained; high page has priority. These are selected examples, "
        "not a random or representative sample.",
        "- High and low describe relative score ordering, "
        "not the sentiment of every sentence. No full review article was read.",
        "",
    ]
    if snapshot.binding.selection_method == "author_confirmed_candidate":
        lines += [
            "- Identity: the author explicitly confirmed this OpenCritic game ID "
            "and edition for the selected IGDB revision. An official cross-ID "
            "link was unavailable; title alone did not establish the binding.",
            "",
        ]
    if snapshot.limitation:
        lines += [f"- Limitation: {literal(snapshot.limitation)}", ""]
    candidates = quote_candidates(snapshot)
    for band, ids in (
        ("Higher-score excerpts", evidence.selection.high),
        ("Lower-score excerpts", evidence.selection.low),
    ):
        lines += [f"### {band}", ""]
        if not ids:
            lines += ["No qualifying excerpt was selected from this bounded page.", ""]
        for key in ids:
            row = snapshot.reviews[candidates[key]]
            lines += [
                f"**{literal(row.outlet_name)}** — normalized score "
                f"{metric(row.normalized_score)}/100; "
                f"original numeric verdict (calculated using supplier base): "
                f"{metric(row.original_numeric_score)} "
                f"({literal(row.score_format_short_name or 'scale not supplied')}).",
                f"Date: {observed(row.published_date)}; platforms: "
                f"{literal(', '.join(row.platforms or ()) or 'Not supplied')}. "
                f"[Original review](<{row.external_url}>)",
                "",
                "> " + literal(row.snippet or ""),
                "",
                f"Evidence: {key}.",
                "",
            ]
    lines += ["### Agent subjective opinion", ""]
    opinion = next(
        (c for c in evidence.claims if c.classification == "analysis_inference"),
        None,
    )
    lines += [
        literal(opinion.statement)
        if opinion
        else "Insufficient eligible excerpt evidence for a subjective opinion.",
        "",
    ]
    if opinion:
        lines += [f"Evidence: {', '.join(opinion.fact_ids)}.", ""]
    lines += [
        f"Source: {evidence.source.source_id}; "
        f"projection SHA-256: {evidence.source.projection_sha256}.",
        "",
    ]
    return "\n".join(lines)
