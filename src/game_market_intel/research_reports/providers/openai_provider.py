"""Bounded OpenAI adapters for the isolated automatic-report pipeline."""

import json
from importlib import resources
from typing import Protocol

from openai import OpenAIError
from pydantic import BaseModel, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.models import (
    FactExtractionContent,
    ProviderStageMetadata,
    ReportSectionDefinition,
    ReportSynthesisContent,
    ResearchObject,
    SourceRecord,
    StructuredFact,
    ValidatedSourceMaterial,
)

FACT_EXTRACTOR_PROMPT_VERSION = "openai-research-fact-extractor-v1"
REPORT_SYNTHESIZER_PROMPT_VERSION = "openai-research-report-synthesizer-v2"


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


def _parse(
    client: OpenAIClient,
    *,
    model: str,
    instructions: str,
    input_text: str,
    text_format: type[BaseModel],
    expected_type: type[FactExtractionContent] | type[ReportSynthesisContent],
    stage: str,
) -> FactExtractionContent | ReportSynthesisContent:
    try:
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=input_text,
            text_format=text_format,
            store=False,
        )
        parsed = response.output_parsed
    except (OpenAIError, ValidationError):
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
        self._instructions = _load_prompt("report_synthesizer_v2.txt")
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
            text_format=ReportSynthesisContent,
            expected_type=ReportSynthesisContent,
            stage="report-synthesis",
        )
        if not isinstance(parsed, ReportSynthesisContent):
            raise ProviderExecutionError("OpenAI report synthesis failed safely.")
        return parsed
