"""Validated contracts shared across ingestion, analysis, and delivery layers."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

ProviderName = Literal["mock", "openai"]
ProviderMode = Literal["offline", "online"]
ResolvedEvidenceId = Annotated[str, Field(pattern=r"^(cmp|fb)-[0-9a-f]{12}$")]


class ContractModel(BaseModel):
    """Strict, immutable base for reproducible pipeline data."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class GameInput(ContractModel):
    name: str = Field(min_length=1)
    genre: str = Field(min_length=1)
    platforms: tuple[str, ...] = Field(min_length=1)
    target_market: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    business_question: str = Field(min_length=1)
    source_label: str = Field(min_length=1)


class CompetitorInput(ContractModel):
    name: str = Field(min_length=1)
    genre: str = Field(min_length=1)
    platforms: tuple[str, ...] = Field(min_length=1)
    positioning: str = Field(min_length=1)
    differentiators: tuple[str, ...] = Field(min_length=1)
    source_label: str = Field(min_length=1)
    source_url: AnyHttpUrl
    source_type: str | None = Field(default=None, min_length=1)


class PlayerFeedbackInput(ContractModel):
    text: str = Field(min_length=1)
    source_label: str = Field(min_length=1)
    source_url: AnyHttpUrl | None = None
    source_type: str | None = Field(default=None, min_length=1)


class NormalizedCompetitor(CompetitorInput):
    evidence_id: str = Field(pattern=r"^cmp-[0-9a-f]{12}$")


class NormalizedPlayerFeedback(PlayerFeedbackInput):
    evidence_id: str = Field(pattern=r"^fb-[0-9a-f]{12}$")


class NormalizedProject(ContractModel):
    game: GameInput
    competitors: tuple[NormalizedCompetitor, ...] = Field(min_length=1)
    player_feedback: tuple[NormalizedPlayerFeedback, ...] = Field(min_length=1)


class SummaryClaim(ContractModel):
    text: str = Field(min_length=1)
    evidence_ids: tuple[str, ...] = Field(min_length=1)


class CompetitorSummaryContent(ContractModel):
    """Structured provider output before trusted metadata is attached."""

    overview: str = Field(min_length=1)
    claims: tuple[SummaryClaim, ...] = Field(min_length=1)


class CompetitorSummary(ContractModel):
    overview: str = Field(min_length=1)
    claims: tuple[SummaryClaim, ...] = Field(min_length=1)
    provider: ProviderName
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)


class PlayerFeedbackTheme(ContractModel):
    title: str = Field(min_length=1)
    sentiment: Literal["positive", "mixed", "negative"]
    analysis: str = Field(min_length=1)
    evidence_ids: tuple[str, ...] = Field(min_length=1)
    classification: Literal["analysis_inference"] = "analysis_inference"


class OpportunityRiskItem(ContractModel):
    kind: Literal["opportunity", "risk"]
    title: str = Field(min_length=1)
    analysis: str = Field(min_length=1)
    evidence_ids: tuple[str, ...] = Field(min_length=1)
    classification: Literal["analysis_inference"] = "analysis_inference"


class RecommendationCandidate(ContractModel):
    title: str = Field(min_length=1)
    classification: Literal["analysis/inference"] = "analysis/inference"
    recommendation_type: Literal[
        "positioning_candidate",
        "product_focus_candidate",
        "risk_mitigation_candidate",
        "research_followup_candidate",
    ]
    rationale: str = Field(min_length=1)
    caveat: str = Field(min_length=1)
    supporting_evidence_ids: tuple[str, ...] = Field(min_length=1)
    derived_from: tuple[str, ...] = Field(min_length=1)


class ExecutiveSnapshotItem(ContractModel):
    label: str = Field(min_length=1)
    item_type: Literal[
        "opportunity_signal",
        "risk_signal",
        "recommendation_candidate_signal",
    ]
    summary: str = Field(min_length=1)
    evidence_ids: tuple[ResolvedEvidenceId, ...] = Field(min_length=1)


class ExecutiveSnapshot(ContractModel):
    classification: Literal["analysis/inference"] = "analysis/inference"
    items: tuple[ExecutiveSnapshotItem, ...] = ()
    coverage_note: str = Field(min_length=1)


class ProviderMetadata(ContractModel):
    provider: ProviderName
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    mode: ProviderMode


class AnalysisTrace(ContractModel):
    generated_at: datetime
    provider: ProviderName
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    feedback_analyzer_version: str = Field(min_length=1)
    opportunity_risk_analyzer_version: str = Field(min_length=1)
    recommendation_candidate_analyzer_version: str = Field(min_length=1)
    executive_snapshot_analyzer_version: str = Field(min_length=1)


class EvidenceAuditExportRow(ContractModel):
    analysis_output: str = Field(min_length=1)
    item: str = Field(min_length=1)
    evidence_scope: str = Field(min_length=1)
    resolved_evidence_ids: tuple[ResolvedEvidenceId, ...] = Field(min_length=1)


class SourceRegisterRow(ContractModel):
    source_label: str = Field(min_length=1)
    source_type: str | None = Field(default=None, min_length=1)
    source_url: str | None = None
    evidence_scope: str = Field(min_length=1)
    evidence_ids: tuple[ResolvedEvidenceId, ...] = Field(min_length=1)

    def as_display_record(self) -> dict[str, str]:
        return {
            "Source label": self.source_label,
            "Source type": self.source_type or "Not supplied",
            "Source URL": str(self.source_url)
            if self.source_url is not None
            else "Not supplied",
            "Evidence scope": self.evidence_scope,
            "Evidence IDs": ", ".join(self.evidence_ids),
        }


class AnalysisExport(ContractModel):
    schema_version: Literal["3c.3"] = "3c.3"
    normalized_inputs: NormalizedProject
    competitor_summary: CompetitorSummary
    player_feedback_themes: tuple[PlayerFeedbackTheme, ...] = Field(min_length=1)
    opportunities_and_risks: tuple[OpportunityRiskItem, ...] = ()
    recommendation_candidates: tuple[RecommendationCandidate, ...] = ()
    executive_snapshot: ExecutiveSnapshot
    evidence_audit: tuple[EvidenceAuditExportRow, ...] = Field(min_length=1)
    source_register: tuple[SourceRegisterRow, ...] = Field(min_length=1)
    analysis_trace: AnalysisTrace
    provider_metadata: ProviderMetadata
    generated_at: datetime
    markdown: str = Field(min_length=1)


class AnalysisResult(ContractModel):
    project: NormalizedProject
    summary: CompetitorSummary
    player_feedback_themes: tuple[PlayerFeedbackTheme, ...] = Field(min_length=1)
    opportunities_and_risks: tuple[OpportunityRiskItem, ...] = ()
    recommendation_candidates: tuple[RecommendationCandidate, ...] = ()
    executive_snapshot: ExecutiveSnapshot
    source_register: tuple[SourceRegisterRow, ...] = Field(min_length=1)
    generated_at: datetime
    markdown: str = Field(min_length=1)
    json_export: str = Field(min_length=1)
