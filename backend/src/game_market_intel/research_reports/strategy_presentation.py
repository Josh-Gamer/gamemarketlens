"""Permission-closed reader projection shared by Web and PDF in every language."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, overload

from pydantic import Field

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import (
    CandidateDecision,
    CompetitionBundle,
    CompetitionScope,
)
from game_market_intel.research_reports.competition_conflicts import (
    PriceDisagreement,
    price_disagreements,
)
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
from game_market_intel.research_reports.strategy_history_figures import HistoryFigure
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.sources.competitive_snapshots import Names
from game_market_intel.sources.igdb_competitive_profile import IgdbCompetitionCandidate
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.research_reports.strategy_semantic_presentation import (
        SemanticPresentation,
    )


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


class ProfileAssessment(Closed):
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    source_sha256: Hash
    source_url: str
    retrieved_at: datetime
    platforms: Names
    genres: Names
    game_modes: Names


class DiscoveryPresentation(Closed):
    assessments: tuple[ProfileAssessment, ...] = Field(max_length=6)
    source_sha256: Hash
    source_url: str
    retrieved_at: datetime
    state: Literal["not_returned", "returned"]
    received_count: int = Field(ge=0, le=128)
    omitted_count: int = Field(ge=0, le=108)
    candidates: tuple[IgdbCompetitionCandidate, ...] = Field(max_length=20)
    decisions: tuple[CandidateDecision, ...] = Field(max_length=20)


class CompetitionPresentation(Closed):
    version: Literal["strategy-reader-v2"] = "strategy-reader-v2"
    analysis_id: Key
    analysis_sha256: Hash
    generated_at: datetime
    synthetic: bool
    scope: CompetitionScope
    findings: tuple[ReviewedFinding, ...] = Field(max_length=16)
    executive_finding_ids: tuple[Key, ...] = Field(max_length=3)
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    history_figures: tuple[HistoryFigure, ...] = Field(max_length=6)
    discovery: DiscoveryPresentation | None
    conflicts: tuple[PriceDisagreement, ...] = Field(max_length=30)
    evidence: tuple[StrategyEvidence, ...] = Field(max_length=192)
    excluded_findings: int = Field(ge=0, le=16)
    role_input_hashes: tuple[Hash, Hash]
    role_output_hashes: tuple[Hash, Hash]


@overload
def present_strategy(
    saved: SavedStrategy, *, now: datetime | None = None
) -> StrategyPresentation: ...


@overload
def present_strategy(
    saved: SavedCompetition, *, now: datetime
) -> CompetitionPresentation: ...


@overload
def present_strategy(
    saved: SavedSemanticResearch, *, now: datetime
) -> SemanticPresentation: ...


def present_strategy(
    saved: SavedStrategy | SavedCompetition | SavedSemanticResearch,
    *,
    now: datetime | None = None,
) -> StrategyPresentation | CompetitionPresentation | SemanticPresentation:
    if isinstance(saved, SavedSemanticResearch):
        from game_market_intel.research_reports.strategy_semantic_presentation import (
            present_semantic,
        )

        if now is None:
            raise ValueError("Semantic presentation requires a current custody check.")
        return present_semantic(saved, now=now)
    if isinstance(saved, SavedCompetition):
        if now is None:
            raise ValueError(
                "Competitive presentation requires a current custody check."
            )
        saved.artifact.bundle.require_retained(now)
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
    conflicts = (
        price_disagreements(saved.artifact.bundle, "reader")
        if isinstance(saved, SavedCompetition)
        else ()
    )
    if isinstance(saved, SavedCompetition):
        cited.update(history.evidence_id for history in saved.history_figures)
        cited.update(key for row in conflicts for key in row.evidence_ids)
    if not cited <= permitted.keys():
        raise ValueError("Strategic reader evidence permission mismatch.")
    data: dict[str, object] = dict(
        analysis_id=artifact.analysis_id,
        analysis_sha256=saved.analysis_sha256,
        generated_at=artifact.generated_at,
        synthetic=artifact.bundle.synthetic,
        scope=(
            saved.artifact.bundle.scope_for("reader")
            if isinstance(saved, SavedCompetition)
            else artifact.bundle.scope
        ),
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
        role_output_hashes=tuple(role.output_sha256 for role in artifact.roles),
    )
    if isinstance(saved, SavedCompetition):
        discovery = present_discovery(saved.artifact.bundle)
        return CompetitionPresentation.model_validate(
            {
                **data,
                "history_figures": tuple(saved.history_figures),
                "discovery": discovery,
                "conflicts": conflicts,
            }
        )
    return StrategyPresentation.model_validate(data)


def present_discovery(bundle: CompetitionBundle) -> DiscoveryPresentation | None:
    source = bundle.discovery
    discovery = None
    if source is not None and source.use.display and source.use.export:
        content = source.content
        permitted_profiles = {
            row.content.profile.source_game_id: row
            for row in bundle.all_profiles
            if row.use.display and row.use.export
        }
        withheld = {
            row.content.profile.source_game_id
            for row in bundle.profiles
            if not (row.use.display and row.use.export)
        }
        discovery = DiscoveryPresentation(
            assessments=tuple(
                ProfileAssessment(
                    igdb_id=number,
                    source_sha256=row.content_sha256,
                    source_url=row.content.profile.canonical_url,
                    retrieved_at=row.content.retrieved_at,
                    platforms=row.content.profile.platforms,
                    genres=row.content.profile.genres,
                    game_modes=row.content.profile.game_modes,
                )
                for number, row in permitted_profiles.items()
            ),
            source_sha256=source.content_sha256,
            source_url=content.profile.canonical_url,
            retrieved_at=content.retrieved_at,
            state=content.similar_field_state,
            received_count=content.similar_received_count,
            omitted_count=content.similar_omitted_count,
            candidates=content.candidates,
            decisions=tuple(
                CandidateDecision(
                    igdb_id=row.igdb_id,
                    role=row.role,
                    reason="Profile text is not permitted."
                    if row.igdb_id in withheld
                    else row.reason,
                )
                for row in bundle.decisions
            ),
        )
    return discovery
