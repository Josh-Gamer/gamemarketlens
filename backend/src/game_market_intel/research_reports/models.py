"""Strict contracts for the isolated automatic-research-report pipeline."""

from datetime import datetime, timedelta
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, ConfigDict, Field, model_validator

from game_market_intel.models import ContractModel

ResearchObjectId = Annotated[str, Field(pattern=r"^game-[0-9a-f]{12}$")]
SourceId = Annotated[str, Field(pattern=r"^src-[0-9a-f]{12}$")]
FactId = Annotated[str, Field(pattern=r"^fact-[0-9a-f]{12}$")]
ClaimId = Annotated[str, Field(pattern=r"^claim-[0-9a-f]{12}$")]
ReportId = Annotated[str, Field(pattern=r"^report-[0-9a-f]{12}$")]

SourceFamily = Literal[
    "identity_official_metadata",
    "official_product_page",
    "official_announcement",
    "player_feedback",
    "competitor_context",
    "analyst_supplied",
]
FactType = Literal[
    "game_profile",
    "product_positioning",
    "core_experience",
    "strength_signal",
    "weakness_signal",
    "player_feedback_signal",
    "competitor_signal",
    "recent_development",
    "opportunity_signal",
    "risk_signal",
    "next_check",
    "limitation",
]
EvidenceClassification = Literal[
    "observation",
    "quotation_summary",
    "analysis_inference",
]
SectionId = Literal[
    "executive_summary",
    "game_profile",
    "product_positioning",
    "core_experience_and_differentiation",
    "strengths",
    "weaknesses_and_player_pain_points",
    "player_feedback_themes",
    "competitor_comparison",
    "recent_developments",
    "opportunities_and_risks",
    "agent_summary_and_next_checks",
    "evidence_and_limitations",
]
SectionStatus = Literal[
    "available",
    "insufficient_evidence",
    "not_collected",
    "source_unavailable",
    "conflicting_sources",
]


def _is_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


class ResearchObjectInput(ContractModel):
    title: str = Field(min_length=1, max_length=200)
    canonical_source: str = Field(min_length=1, max_length=100)
    canonical_source_id: str = Field(min_length=1, max_length=200)
    canonical_url: AnyHttpUrl
    revision: int = Field(gt=0)


class SourceMaterialInput(ContractModel):
    source_key: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    source_family: SourceFamily
    source_type: str = Field(min_length=1, max_length=100)
    source_label: str = Field(min_length=1, max_length=200)
    canonical_url: AnyHttpUrl
    provider_source_id: str = Field(min_length=1, max_length=200)
    retrieved_at: datetime
    published_at: datetime | None
    language: str | None = Field(default=None, min_length=1, max_length=50)
    platform: str | None = Field(default=None, min_length=1, max_length=100)
    region: str | None = Field(default=None, min_length=1, max_length=100)
    time_scope: str | None = Field(default=None, min_length=1, max_length=200)
    attribution: str = Field(min_length=1, max_length=300)
    reuse_note: str = Field(min_length=1, max_length=500)
    content_text: str = Field(min_length=1, max_length=8000)
    collection_method: Literal["checked_in_fixture"]

    @model_validator(mode="after")
    def validate_timestamps(self) -> "SourceMaterialInput":
        if not _is_aware(self.retrieved_at):
            raise ValueError("retrieved_at must be timezone-aware")
        if self.published_at is not None:
            if not _is_aware(self.published_at):
                raise ValueError("published_at must be timezone-aware")
            if self.published_at > self.retrieved_at:
                raise ValueError("published_at must not be later than retrieved_at")
        return self


class ResearchSourcePacket(ContractModel):
    schema_version: Literal["research_source_packet_v1"]
    packet_id: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    label: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=1000)
    research_object: ResearchObjectInput
    sources: tuple[SourceMaterialInput, ...] = Field(min_length=1, max_length=12)
    packet_limitations: tuple[str, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_packet_bounds(self) -> "ResearchSourcePacket":
        source_keys = [source.source_key for source in self.sources]
        if len(source_keys) != len(set(source_keys)):
            raise ValueError("source_key values must be unique")
        canonical_records = [
            (str(source.canonical_url), source.provider_source_id)
            for source in self.sources
        ]
        if len(canonical_records) != len(set(canonical_records)):
            raise ValueError("canonical source records must be unique")
        if sum(len(source.content_text) for source in self.sources) > 48000:
            raise ValueError("packet source content exceeds 48000 characters")
        for limitation in self.packet_limitations:
            if not 1 <= len(limitation) <= 500:
                raise ValueError("packet limitations must be 1-500 characters")
        return self


class ResearchObject(ResearchObjectInput):
    research_object_id: ResearchObjectId


class SourceRecord(ContractModel):
    source_id: SourceId
    research_object_id: ResearchObjectId
    research_object_revision: int = Field(gt=0)
    source_family: SourceFamily
    source_type: str = Field(min_length=1, max_length=100)
    source_label: str = Field(min_length=1, max_length=200)
    canonical_url: AnyHttpUrl
    provider_source_id: str = Field(min_length=1, max_length=200)
    retrieved_at: datetime
    published_at: datetime | None
    language: str | None = Field(default=None, min_length=1, max_length=50)
    platform: str | None = Field(default=None, min_length=1, max_length=100)
    region: str | None = Field(default=None, min_length=1, max_length=100)
    time_scope: str | None = Field(default=None, min_length=1, max_length=200)
    attribution: str = Field(min_length=1, max_length=300)
    reuse_note: str = Field(min_length=1, max_length=500)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    safe_excerpt: str = Field(min_length=1, max_length=500)
    validation_outcome: Literal["validated"] = "validated"

    @model_validator(mode="after")
    def validate_timestamps(self) -> "SourceRecord":
        if not _is_aware(self.retrieved_at):
            raise ValueError("retrieved_at must be timezone-aware")
        if self.published_at is not None:
            if not _is_aware(self.published_at):
                raise ValueError("published_at must be timezone-aware")
            if self.published_at > self.retrieved_at:
                raise ValueError("published_at must not be later than retrieved_at")
        return self


class ValidatedSourceMaterial(ContractModel):
    """Process-local validated material; never part of the public export."""

    source_record: SourceRecord
    content_text: str = Field(min_length=1, max_length=8000)


class SourceReference(ContractModel):
    source_id: SourceId
    locator: str = Field(min_length=1, max_length=300)


class FactDraft(ContractModel):
    fact_type: FactType
    subject: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=800)
    classification: EvidenceClassification
    source_references: tuple[SourceReference, ...] = Field(min_length=1, max_length=8)
    conflict_group: str | None = Field(default=None, min_length=1, max_length=200)
    limitation: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_unique_source_references(self) -> "FactDraft":
        references = [
            (reference.source_id, reference.locator)
            for reference in self.source_references
        ]
        if len(references) != len(set(references)):
            raise ValueError("fact source references must be unique")
        return self


class FactExtractionContent(ContractModel):
    facts: tuple[FactDraft, ...] = Field(min_length=1, max_length=64)


class StructuredFact(FactDraft):
    fact_id: FactId
    research_object_id: ResearchObjectId
    research_object_revision: int = Field(gt=0)


class ClaimDraft(ContractModel):
    title: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=1200)
    classification: EvidenceClassification
    fact_ids: tuple[FactId, ...] = Field(min_length=1, max_length=12)
    importance: Literal["primary", "supporting"]

    @model_validator(mode="after")
    def validate_unique_fact_references(self) -> "ClaimDraft":
        if len(self.fact_ids) != len(set(self.fact_ids)):
            raise ValueError("claim fact references must be unique")
        return self


class ReportSectionDraft(ContractModel):
    section_id: SectionId
    status: SectionStatus
    summary: str | None = Field(default=None, min_length=1, max_length=4000)
    limitation: str | None = Field(default=None, min_length=1, max_length=1000)
    claims: tuple[ClaimDraft, ...] = Field(default=(), max_length=48)

    @model_validator(mode="after")
    def validate_status_contract(self) -> "ReportSectionDraft":
        if self.status == "available":
            if self.summary is None or not self.claims:
                raise ValueError(
                    "available sections require a summary and at least one claim"
                )
        elif self.claims or self.limitation is None:
            raise ValueError(
                "unavailable sections require a limitation and cannot contain claims"
            )
        return self


class ReportSynthesisContent(ContractModel):
    sections: tuple[ReportSectionDraft, ...] = Field(
        min_length=12,
        max_length=12,
        description=(
            "Exactly twelve sections in the supplied order. Across all section "
            "claims, 1-5 must be primary and all remaining claims must be "
            "supporting. Unsupported or unavailable sections cannot be used to "
            "manufacture primary claims."
        ),
    )


class ReportClaim(ClaimDraft):
    claim_id: ClaimId
    research_object_id: ResearchObjectId
    research_object_revision: int = Field(gt=0)
    section_id: SectionId


class ReportSectionDefinition(ContractModel):
    section_id: SectionId
    title: str = Field(min_length=1, max_length=200)


class ReportSection(ContractModel):
    section_id: SectionId
    title: str = Field(min_length=1, max_length=200)
    status: SectionStatus
    summary: str | None = Field(default=None, min_length=1, max_length=4000)
    limitation: str | None = Field(default=None, min_length=1, max_length=1000)
    claim_ids: tuple[ClaimId, ...] = Field(default=(), max_length=48)

    @model_validator(mode="after")
    def validate_status_contract(self) -> "ReportSection":
        if self.status == "available":
            if self.summary is None or not self.claim_ids:
                raise ValueError(
                    "available sections require a summary and at least one claim"
                )
        elif self.claim_ids or self.limitation is None:
            raise ValueError(
                "unavailable sections require a limitation and cannot contain claims"
            )
        return self


class ClaimEvidenceAuditRow(ContractModel):
    claim_id: ClaimId
    section_id: SectionId
    resolved_fact_ids: tuple[FactId, ...] = Field(min_length=1, max_length=12)
    resolved_source_ids: tuple[SourceId, ...] = Field(min_length=1, max_length=96)


class ProviderStageMetadata(ContractModel):
    provider: Literal["mock", "openai"]
    model: str = Field(min_length=1, max_length=200)
    prompt_version: str = Field(min_length=1, max_length=200)
    mode: Literal["offline", "online"]


class ResearchReportProviderMetadata(ContractModel):
    provider: Literal["mock", "openai"]
    mode: Literal["offline", "online"]
    extractor_model: str = Field(min_length=1, max_length=200)
    extractor_prompt_version: str = Field(min_length=1, max_length=200)
    synthesizer_model: str = Field(min_length=1, max_length=200)
    synthesizer_prompt_version: str = Field(min_length=1, max_length=200)
    provider_call_count: int = Field(ge=0, le=2)


class AutomaticResearchReportExport(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=False)

    schema_version: Literal["automatic_research_report_v1"] = (
        "automatic_research_report_v1"
    )
    report_contract_version: Literal["general_game_report_v1"] = (
        "general_game_report_v1"
    )
    report_id: ReportId
    research_object: ResearchObject
    source_records: tuple[SourceRecord, ...] = Field(min_length=1, max_length=12)
    structured_facts: tuple[StructuredFact, ...] = Field(min_length=1, max_length=64)
    report_claims: tuple[ReportClaim, ...] = Field(min_length=1, max_length=48)
    sections: tuple[ReportSection, ...] = Field(min_length=12, max_length=12)
    top_finding_claim_ids: tuple[ClaimId, ...] = Field(min_length=1, max_length=5)
    claim_evidence_audit: tuple[ClaimEvidenceAuditRow, ...] = Field(
        min_length=1,
        max_length=48,
    )
    provider_metadata: ResearchReportProviderMetadata
    generated_at: datetime
    markdown: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_generated_at(self) -> "AutomaticResearchReportExport":
        if not _is_aware(self.generated_at):
            raise ValueError("generated_at must be timezone-aware")
        if self.generated_at.utcoffset() != timedelta(0):
            raise ValueError("generated_at must use UTC")
        return self


class ResearchReportResult(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=False)

    report: AutomaticResearchReportExport
    markdown: str = Field(min_length=1)
    json_export: str = Field(min_length=1)
