"""Validated semantic reader projection, with explicit partial completion.

Stored numeric proofs are checked before producing plain reader text. Neither
proof internals nor failed provider content are exposed to Web/PDF readers.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    CompetitionScope,
)
from game_market_intel.research_reports.competition_conflicts import (
    PriceDisagreement,
    price_disagreements,
)
from game_market_intel.research_reports.strategy_contract import (
    FindingContent,
    Hash,
    Key,
    Language,
    StrategyEvidence,
    Text,
)
from game_market_intel.research_reports.strategy_figures import StrategyFigure
from game_market_intel.research_reports.strategy_history_figures import HistoryFigure
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_presentation import (
    DiscoveryPresentation,
    present_discovery,
)
from game_market_intel.research_reports.strategy_reader_bindings import (
    ReaderSourceBinding,
    reader_source_bindings,
)
from game_market_intel.research_reports.strategy_reader_exclusions import (
    ReaderExclusion,
    reader_exclusions,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    BoundDecision,
    BoundFinding,
    BoundWording,
)
from game_market_intel.sources.itad_projection import Closed


class ReaderWording(Closed):
    """Plain projection of already validated wording, never model input."""

    en: Text
    zh_cn: Text
    zh_tw: Text

    def read(self, language: Language) -> str:
        return (
            self.en
            if language == "en"
            else (self.zh_cn if language == "zh-CN" else self.zh_tw)
        )


class ReaderFinding(FindingContent[ReaderWording]):
    """The same finding semantics without exposing numeric proof internals."""


class ReaderDecision(Closed):
    finding_id: Key
    status: Literal["supported", "limited"]
    reason: ReaderWording
    checked_evidence_ids: tuple[Key, ...] = Field(min_length=1, max_length=24)


class NumericContext(Closed):
    reference: Key
    evidence_id: Key
    wording: ReaderWording


class ReviewedSemanticFinding(Closed):
    finding: ReaderFinding
    review: ReaderDecision
    numeric_context: tuple[NumericContext, ...] = Field(max_length=192)
    confidence: Literal["limited", "moderate", "strong"]


class SemanticPresentation(Closed):
    version: Literal["strategy-reader-v4", "strategy-reader-v5"] = "strategy-reader-v4"
    source_bindings: tuple[ReaderSourceBinding, ...] | None = Field(
        default=None, max_length=192, exclude_if=lambda value: value is None
    )
    analysis_id: Key
    analysis_sha256: Hash
    generated_at: datetime
    synthetic: bool
    scope: CompetitionScope
    findings: tuple[ReviewedSemanticFinding, ...] = Field(max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(max_length=3)
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    history_figures: tuple[HistoryFigure, ...] = Field(max_length=6)
    discovery: DiscoveryPresentation | None
    conflicts: tuple[PriceDisagreement, ...] = Field(max_length=30)
    evidence: tuple[StrategyEvidence, ...] = Field(max_length=192)
    excluded_findings: int = Field(ge=0, le=16)
    partial: bool
    exclusions: tuple[ReaderExclusion, ...] = Field(max_length=20)
    role_input_hashes: tuple[Hash, Hash]
    role_output_hashes: tuple[Hash, Hash]


def _word(value: BoundWording) -> dict[str, str]:
    template, facts = value.proof.template, value.numeric_facts
    return {
        "en": template.render(facts, "en", detailed=False),
        "zh_cn": template.render(facts, "zh-CN", detailed=False),
        "zh_tw": template.render(facts, "zh-TW", detailed=False),
    }


def _context(wording: list[BoundWording]) -> tuple[NumericContext, ...]:
    # Deduplicate repeated values within a finding, never across different
    # subjects, scopes or observation times (all participate in the reference).
    facts = {
        fact.reference: fact for word in wording for fact in word.numeric_facts.facts
    }
    return tuple(
        NumericContext(
            reference=fact.reference,
            evidence_id=fact.evidence_id,
            wording=ReaderWording(
                en=fact.read("en"), zh_cn=fact.read("zh-CN"), zh_tw=fact.read("zh-TW")
            ),
        )
        for fact in facts.values()
    )


def _finding(finding: BoundFinding, decision: BoundDecision) -> ReviewedSemanticFinding:
    data = finding.model_dump()
    wording = [decision.reason]
    for key in (
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
    ):
        value: BoundWording | None = getattr(finding, key)
        data[key] = _word(value) if value is not None else None
        if value is not None:
            wording.append(value)
    return ReviewedSemanticFinding(
        finding=ReaderFinding.model_validate(data),
        review=ReaderDecision(
            finding_id=decision.finding_id,
            status=decision.status,
            reason=ReaderWording.model_validate(_word(decision.reason)),
            checked_evidence_ids=decision.checked_evidence_ids,
        ),
        numeric_context=_context(wording),
        confidence="limited" if decision.status == "limited" else finding.confidence,
    )


def present_semantic(
    saved: SavedSemanticResearch, *, now: datetime
) -> SemanticPresentation:
    # Rebuild authority even for objects created with model_copy/model_construct.
    saved = SavedSemanticResearch.model_validate_json(saved.model_dump_json())
    saved.require_readable(now)
    artifact, bundle = saved.artifact, saved.artifact.bundle
    permitted = {
        row.evidence_id: row
        for row in bundle.evidence
        if row.web_allowed and row.pdf_allowed
    }
    decisions = {row.finding_id: row for row in artifact.review.decisions}
    findings = tuple(
        _finding(row, decisions[row.finding_id])
        for row in artifact.accepted
        if set((*row.supports, *row.counterevidence)) <= permitted.keys()
    )
    accepted = {row.finding.finding_id for row in findings}
    cited = {
        key
        for row in findings
        for key in (*row.finding.supports, *row.finding.counterevidence)
    } | {
        key
        for figure in saved.figures
        for row in figure.rows
        for key in row.evidence_ids
    }
    # C adds independently retained evidence; it does not replace B discovery,
    # disagreements or the channel-specific permissions of its underlying scope.
    base = bundle.base if isinstance(bundle, NewsStrategyBundle) else bundle
    conflicts = (
        price_disagreements(base, "reader")
        if isinstance(base, CompetitionBundle)
        else ()
    )
    cited.update(figure.evidence_id for figure in saved.history_figures)
    cited.update(key for row in conflicts for key in row.evidence_ids)
    if not cited <= permitted.keys():
        raise ValueError("Semantic reader evidence permission mismatch.")
    excluded = (
        len(artifact.synthesis.findings)
        + sum(
            row.reason != "summary_reference_invalid"
            for row in artifact.synthesis.excluded
        )
        - len(findings)
    )
    visible_evidence = tuple(row for key, row in permitted.items() if key in cited)
    return SemanticPresentation(
        version="strategy-reader-v5"
        if isinstance(bundle, NewsStrategyBundle)
        else "strategy-reader-v4",
        source_bindings=(
            reader_source_bindings(bundle, visible_evidence)
            if isinstance(bundle, NewsStrategyBundle)
            else None
        ),
        analysis_id=artifact.analysis_id,
        analysis_sha256=saved.analysis_sha256,
        generated_at=artifact.generated_at,
        synthetic=bundle.synthetic,
        scope=CompetitionScope.model_validate(
            (
                bundle.scope_for("reader")
                if isinstance(bundle, (CompetitionBundle, NewsStrategyBundle))
                else bundle.scope
            ).model_dump()
        ),
        findings=findings,
        executive_finding_ids=tuple(
            key for key in artifact.review.executive_finding_ids if key in accepted
        ),
        figures=saved.figures,
        history_figures=saved.history_figures,
        discovery=(
            present_discovery(base) if isinstance(base, CompetitionBundle) else None
        ),
        conflicts=conflicts,
        evidence=visible_evidence,
        excluded_findings=excluded,
        partial=artifact.partial or bool(excluded),
        exclusions=reader_exclusions(artifact, frozenset(accepted)),
        role_input_hashes=(
            artifact.roles[0].input_sha256,
            artifact.roles[1].input_sha256,
        ),
        role_output_hashes=(
            artifact.roles[0].prepared_output_sha256,
            artifact.roles[1].prepared_output_sha256,
        ),
    )
