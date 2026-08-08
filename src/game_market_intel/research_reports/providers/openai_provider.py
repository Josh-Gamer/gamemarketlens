"""Bounded OpenAI adapters for the isolated automatic-report pipeline."""

import json
from importlib import resources
from typing import Protocol

from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
    FactDraft,
    ProviderStageMetadata,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)

FACT_EXTRACTOR_PROMPT_VERSION = "openai-research-unstructured-fact-extractor-v2"
SELECTED_PROFILE_FACT_EXTRACTOR_PROMPT_VERSION = (
    "openai-research-selected-profile-fact-extractor-v1"
)
REPORT_SYNTHESIZER_PROMPT_VERSION = "openai-research-report-synthesizer-v6"
_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE = (
    "The fact-extraction output did not satisfy the required structured contract."
)
_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE = (
    "The OpenAI report-synthesis output did not satisfy the required "
    "structured contract."
)


OpenAIReportFactSelectionContent = ReportFactSelectionPlan


class OpenAISelectedProfileFactDraft(FactDraft):
    """Provider-only selected-profile draft with one source-local reference."""

    source_references: tuple[SourceReference, ...] = Field(
        min_length=1,
        max_length=1,
    )


class OpenAISelectedProfileFactExtractionContent(ContractModel):
    """Provider-only selected-profile extraction result; zero facts is valid."""

    facts: tuple[OpenAISelectedProfileFactDraft, ...] = Field(
        default=(),
        max_length=64,
    )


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
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> str:
    payload = {
        "research_object": {
            "research_object_id": research_object.research_object_id,
            "title": research_object.title,
            "revision": research_object.revision,
        },
        "sources": [
            {
                "source_id": source.material.source_record.source_id,
                "source_family": source.material.source_record.source_family,
                "source_type": source.material.source_record.source_type,
                "segments": [
                    {
                        "source_id": segment.source_id,
                        "locator": segment.locator,
                        "segment_kind": segment.segment_kind,
                        "text": segment.text,
                        "allowed_fact_types": segment.allowed_fact_types,
                        "allowed_classifications": segment.allowed_classifications,
                        "maximum_facts": segment.maximum_facts,
                    }
                    for segment in source.unstructured_segments
                ],
            }
            for source in sources
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "<untrusted_research_text_segments>\n"
        f"{serialized}\n"
        "</untrusted_research_text_segments>"
    )


def _serialize_synthesizer_input(
    research_object: ResearchObject,
    primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
) -> str:
    payload = {
        "research_object": {
            "research_object_id": research_object.research_object_id,
            "title": research_object.title,
            "revision": research_object.revision,
        },
        "primary_candidates": [
            candidate.model_dump(mode="json", exclude_none=True)
            for candidate in primary_candidates
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        f"<primary_fact_selection_input>\n{serialized}\n</primary_fact_selection_input>"
    )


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
        self._instructions = _load_prompt("fact_extractor_v2.txt")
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
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        return _parse(
            self._client,
            model=self._model,
            instructions=self._instructions,
            input_text=_serialize_extractor_input(research_object, sources),
            text_format=FactExtractionResult,
            expected_type=FactExtractionResult,
            stage="fact-extraction",
        )


class OpenAISelectedProfileStructuredFactExtractor:
    """Extract source-local facts for current selected profile report presets."""

    def __init__(self, client: OpenAIClient, model: str) -> None:
        self._client = client
        self._model = model
        self._instructions = _load_prompt("fact_extractor_selected_profile_v1.txt")
        self._metadata = ProviderStageMetadata(
            provider="openai",
            model=model,
            prompt_version=SELECTED_PROFILE_FACT_EXTRACTOR_PROMPT_VERSION,
            mode="online",
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        parsed = _parse(
            self._client,
            model=self._model,
            instructions=self._instructions,
            input_text=_serialize_extractor_input(research_object, sources),
            text_format=OpenAISelectedProfileFactExtractionContent,
            expected_type=OpenAISelectedProfileFactExtractionContent,
            stage="fact-extraction",
            validation_error_message=_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE,
        )
        return FactExtractionResult(
            facts=tuple(
                FactDraft.model_validate(fact.model_dump(mode="python"))
                for fact in parsed.facts
            )
        )


class OpenAIResearchReportSynthesizer:
    def __init__(self, client: OpenAIClient, model: str) -> None:
        self._client = client
        self._model = model
        self._instructions = _load_prompt("report_synthesizer_v6.txt")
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
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan:
        parsed = _parse(
            self._client,
            model=self._model,
            instructions=self._instructions,
            input_text=_serialize_synthesizer_input(
                research_object,
                primary_candidates,
            ),
            text_format=OpenAIReportFactSelectionContent,
            expected_type=OpenAIReportFactSelectionContent,
            stage="report-synthesis",
            validation_error_message=_REPORT_SYNTHESIS_OUTPUT_INVALID_MESSAGE,
        )
        return parsed
