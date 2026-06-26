"""Validated contracts shared across ingestion, analysis, and delivery layers."""

from datetime import datetime
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

ProviderName = Literal["mock", "openai"]
ProviderMode = Literal["offline", "online"]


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


class PlayerFeedbackInput(ContractModel):
    text: str = Field(min_length=1)
    source_label: str = Field(min_length=1)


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


class ProviderMetadata(ContractModel):
    provider: ProviderName
    model: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    mode: ProviderMode


class AnalysisExport(ContractModel):
    schema_version: Literal["2e.1"] = "2e.1"
    normalized_inputs: NormalizedProject
    competitor_summary: CompetitorSummary
    player_feedback_themes: tuple[PlayerFeedbackTheme, ...] = Field(min_length=1)
    opportunities_and_risks: tuple[OpportunityRiskItem, ...] = ()
    provider_metadata: ProviderMetadata
    generated_at: datetime
    markdown: str = Field(min_length=1)


class AnalysisResult(ContractModel):
    project: NormalizedProject
    summary: CompetitorSummary
    player_feedback_themes: tuple[PlayerFeedbackTheme, ...] = Field(min_length=1)
    opportunities_and_risks: tuple[OpportunityRiskItem, ...] = ()
    generated_at: datetime
    markdown: str = Field(min_length=1)
    json_export: str = Field(min_length=1)
