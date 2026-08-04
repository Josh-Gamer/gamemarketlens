"""Bounded OpenAI adapters for the isolated automatic-report pipeline."""

import json
from importlib import resources
from typing import Annotated, Literal, Protocol

from openai import OpenAIError
from pydantic import BaseModel, BeforeValidator, Field, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.models import (
    EvidenceClassification,
    FactExtractionContent,
    FactId,
    ProviderStageMetadata,
    ReportSectionDefinition,
    ReportSynthesisContent,
    ResearchObject,
    SectionId,
    SourceRecord,
    StructuredFact,
    ValidatedSourceMaterial,
)

FACT_EXTRACTOR_PROMPT_VERSION = "openai-research-fact-extractor-v1"
REPORT_SYNTHESIZER_PROMPT_VERSION = "openai-research-report-synthesizer-v4"
_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE = (
    "The OpenAI report-synthesis output did not satisfy the required "
    "structured contract."
)


def _reject_claim_key_surrounding_whitespace(value: object) -> object:
    if isinstance(value, str) and value != value.strip():
        raise ValueError("temporary claim keys cannot contain surrounding whitespace")
    return value


OpenAIClaimKey = Annotated[
    str,
    Field(
        max_length=80,
        pattern=r"^draft-[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
    BeforeValidator(_reject_claim_key_surrounding_whitespace),
]


class OpenAIClaimDraft(ContractModel):
    claim_key: OpenAIClaimKey
    title: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=1200)
    classification: EvidenceClassification
    fact_ids: tuple[FactId, ...] = Field(min_length=1, max_length=12)


class OpenAIAvailableReportSectionDraft(ContractModel):
    section_id: SectionId
    status: Literal["available"]
    summary: str = Field(min_length=1, max_length=4000)
    limitation: str | None = Field(min_length=1, max_length=1000)
    claims: tuple[OpenAIClaimDraft, ...] = Field(min_length=1, max_length=48)


class OpenAIUnavailableReportSectionDraft(ContractModel):
    section_id: SectionId
    status: Literal[
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    ]
    summary: str | None = Field(min_length=1, max_length=4000)
    limitation: str = Field(min_length=1, max_length=1000)
    claims: tuple[OpenAIClaimDraft, ...] = Field(max_length=0)


# A plain nested union emits supported ``anyOf`` instead of ``oneOf``/discriminator.
OpenAIReportSectionDraft = (
    OpenAIAvailableReportSectionDraft | OpenAIUnavailableReportSectionDraft
)


class OpenAIReportSynthesisContent(ContractModel):
    """Strict provider-only report draft with bounded primary selection.

    Exactly twelve sections must remain in supplied order and obey the available
    or unavailable status contract. Every provider claim has one temporary,
    report-unique claim key that is not a trusted claim ID. The top-level selector
    chooses 1-5 keys across the whole report; each selected key must resolve to
    exactly one claim, claim keys and selector keys must not repeat, and every
    unselected claim becomes supporting. Selector order is membership-only and
    does not reorder report content.
    """

    sections: tuple[OpenAIReportSectionDraft, ...] = Field(
        min_length=12,
        max_length=12,
        description=(
            "Exactly twelve sections in the supplied order. Available sections "
            "require a nonempty summary and at least one supported claim. "
            "Unavailable sections require a nonempty limitation and zero claims. "
            "Every claim requires a temporary unique claim_key. The separate "
            "primary_claim_keys selector chooses 1-5 claims across the report; "
            "unselected claims become supporting without reordering content."
        ),
    )
    primary_claim_keys: tuple[OpenAIClaimKey, ...] = Field(
        min_length=1,
        max_length=5,
    )


def _project_openai_report_synthesis(
    content: OpenAIReportSynthesisContent,
) -> ReportSynthesisContent:
    claims_by_key: dict[str, OpenAIClaimDraft] = {}
    for section in content.sections:
        for claim in section.claims:
            if claim.claim_key in claims_by_key:
                raise ProviderExecutionError(_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE)
            claims_by_key[claim.claim_key] = claim

    primary_keys = content.primary_claim_keys
    if len(primary_keys) != len(set(primary_keys)):
        raise ProviderExecutionError(_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE)
    if any(key not in claims_by_key for key in primary_keys):
        raise ProviderExecutionError(_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE)
    primary_membership = set(primary_keys)

    section_payloads: list[dict[str, object]] = []
    for section in content.sections:
        section_payload = section.model_dump(mode="python", exclude={"claims"})
        section_payload["claims"] = [
            {
                **claim.model_dump(mode="python", exclude={"claim_key"}),
                "importance": (
                    "primary" if claim.claim_key in primary_membership else "supporting"
                ),
            }
            for claim in section.claims
        ]
        section_payloads.append(section_payload)

    try:
        return ReportSynthesisContent.model_validate({"sections": section_payloads})
    except (ValidationError, TypeError, ValueError):
        raise ProviderExecutionError(_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE) from None


class OpenAIParsedResponse(Protocol):
    @property
    def output_parsed(self) -> object | None: ...


class OpenAIResponsesClient(Protocol):
    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse: ...


class OpenAIClient(Protocol):
    @property
    def responses(self) -> OpenAIResponsesClient: ...


def _load_prompt(filename: str) -> str:
    prompt = resources.files(
        "game_market_intel.research_reports.providers.prompts"
    ).joinpath(filename)
    return prompt.read_text(encoding="utf-8")


def _serialize_extractor_input(
    research_object: ResearchObject,
    sources: tuple[ValidatedSourceMaterial, ...],
) -> str:
    payload = {
        "research_object": research_object.model_dump(mode="json"),
        "sources": [
            {
                "source_record": material.source_record.model_dump(mode="json"),
                "content_text": material.content_text,
            }
            for material in sources
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "<untrusted_research_source_packet>\n"
        f"{serialized}\n"
        "</untrusted_research_source_packet>"
    )


def _serialize_synthesizer_input(
    research_object: ResearchObject,
    source_records: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    section_contract: tuple[ReportSectionDefinition, ...],
) -> str:
    payload = {
        "research_object": research_object.model_dump(mode="json"),
        "safe_source_records": [
            source.model_dump(mode="json") for source in source_records
        ],
        "structured_facts": [fact.model_dump(mode="json") for fact in facts],
        "section_contract": [
            section.model_dump(mode="json") for section in section_contract
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return f"<validated_research_facts>\n{serialized}\n</validated_research_facts>"


def _parse[ParsedContent: BaseModel](
    client: OpenAIClient,
    *,
    model: str,
    instructions: str,
    input_text: str,
    text_format: type[ParsedContent],
    expected_type: type[ParsedContent],
    stage: str,
    validation_error_message: str | None = None,
) -> ParsedContent:
    try:
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=input_text,
            text_format=text_format,
            store=False,
        )
        parsed = response.output_parsed
    except OpenAIError:
        raise ProviderExecutionError(
            f"The OpenAI {stage} request failed safely. "
            "Verify provider access and configuration."
        ) from None
    except ValidationError:
        if validation_error_message is not None:
            raise ProviderExecutionError(validation_error_message) from None
        raise ProviderExecutionError(
            f"The OpenAI {stage} request failed safely. "
            "Verify provider access and configuration."
        ) from None
    except Exception:
        raise ProviderExecutionError(
            f"The OpenAI {stage} request failed safely. "
            "Verify provider access and configuration."
        ) from None
    if not isinstance(parsed, expected_type):
        raise ProviderExecutionError(
            f"OpenAI did not return valid structured {stage} output."
        )
    return parsed


class OpenAIStructuredFactExtractor:
    def __init__(self, client: OpenAIClient, model: str) -> None:
        self._client = client
        self._model = model
        self._instructions = _load_prompt("fact_extractor_v1.txt")
        self._metadata = ProviderStageMetadata(
            provider="openai",
            model=model,
            prompt_version=FACT_EXTRACTOR_PROMPT_VERSION,
            mode="online",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        parsed = _parse(
            self._client,
            model=self._model,
            instructions=self._instructions,
            input_text=_serialize_extractor_input(research_object, sources),
            text_format=FactExtractionContent,
            expected_type=FactExtractionContent,
            stage="fact-extraction",
        )
        if not isinstance(parsed, FactExtractionContent):
            raise ProviderExecutionError("OpenAI fact extraction failed safely.")
        return parsed


class OpenAIResearchReportSynthesizer:
    def __init__(self, client: OpenAIClient, model: str) -> None:
        self._client = client
        self._model = model
        self._instructions = _load_prompt("report_synthesizer_v4.txt")
        self._metadata = ProviderStageMetadata(
            provider="openai",
            model=model,
            prompt_version=REPORT_SYNTHESIZER_PROMPT_VERSION,
            mode="online",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def synthesize(
        self,
        research_object: ResearchObject,
        source_records: tuple[SourceRecord, ...],
        facts: tuple[StructuredFact, ...],
        section_contract: tuple[ReportSectionDefinition, ...],
    ) -> ReportSynthesisContent:
        parsed = _parse(
            self._client,
            model=self._model,
            instructions=self._instructions,
            input_text=_serialize_synthesizer_input(
                research_object,
                source_records,
                facts,
                section_contract,
            ),
            text_format=OpenAIReportSynthesisContent,
            expected_type=OpenAIReportSynthesisContent,
            stage="report-synthesis",
            validation_error_message=_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE,
        )
        return _project_openai_report_synthesis(parsed)
