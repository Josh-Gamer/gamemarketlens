"""Permission-closed reader projection shared by Web and PDF in every language."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    ReviewDecision,
    StrategyEvidence,
    StrategyFinding,
    StrategyScope,
)
from game_market_intel.research_reports.strategy_figures import (
    SavedStrategy,
    StrategyFigure,
)
from game_market_intel.sources.itad_projection import Closed


class ReviewedFinding(Closed):
    finding: StrategyFinding
    review: ReviewDecision
    # Independent review can lower, never silently raise, reported confidence.
    confidence: Literal["limited", "moderate", "strong"]


class StrategyPresentation(Closed):
    version: Literal["strategy-reader-v1"] = "strategy-reader-v1"
    analysis_id: Key
    analysis_sha256: Hash
    generated_at: datetime
    synthetic: bool
    scope: StrategyScope
    findings: tuple[ReviewedFinding, ...] = Field(max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(max_length=3)
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    evidence: tuple[StrategyEvidence, ...] = Field(max_length=192)
    excluded_findings: int = Field(ge=0, le=16)
    role_input_hashes: tuple[Hash, Hash]
    role_output_hashes: tuple[Hash, Hash]


def present_strategy(saved: SavedStrategy) -> StrategyPresentation:
    artifact = saved.artifact
    permitted = {
        row.evidence_id: row
        for row in artifact.bundle.evidence
        if row.web_allowed and row.pdf_allowed
    }
    decisions = {row.finding_id: row for row in artifact.review.decisions}
    findings = tuple(
        ReviewedFinding(
            finding=row,
            review=decisions[row.finding_id],
            confidence="limited"
            if decisions[row.finding_id].status == "limited"
            else row.confidence,
        )
        for row in artifact.accepted
        if set((*row.supports, *row.counterevidence)) <= permitted.keys()
    )
    accepted_ids = {row.finding.finding_id for row in findings}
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
    if not cited <= permitted.keys():
        raise ValueError("Strategic reader evidence permission mismatch.")
    return StrategyPresentation(
        analysis_id=artifact.analysis_id,
        analysis_sha256=saved.analysis_sha256,
        generated_at=artifact.generated_at,
        synthetic=artifact.bundle.synthetic,
        scope=artifact.bundle.scope,
        findings=findings,
        executive_finding_ids=tuple(
            key
            for key in artifact.synthesis.executive_finding_ids
            if key in accepted_ids
        ),
        figures=saved.figures,
        evidence=tuple(row for key, row in permitted.items() if key in cited),
        excluded_findings=len(artifact.synthesis.findings) - len(findings),
        role_input_hashes=(
            artifact.roles[0].input_sha256,
            artifact.roles[1].input_sha256,
        ),
        role_output_hashes=(
            artifact.roles[0].output_sha256,
            artifact.roles[1].output_sha256,
        ),
    )
