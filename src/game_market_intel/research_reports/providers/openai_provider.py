"""Bounded OpenAI adapters for the isolated automatic-report pipeline."""

import json
from dataclasses import dataclass
from importlib import resources
from typing import Literal, Protocol

from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    ResearchFactBudgetPlanV1,
    selected_igdb_profile_budget,
    selected_igdb_steam_store_budget,
)
from game_market_intel.research_reports.models import (
    EvidenceClassification,
    FactDraft,
    FactType,
    ProviderStageMetadata,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_STORYLINE_LOCATOR,
    IGDB_SUMMARY_LOCATOR,
    STEAM_ABOUT_TEXT_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    SegmentKind,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)

FACT_EXTRACTOR_PROMPT_VERSION = "openai-research-unstructured-fact-extractor-v2"
SELECTED_PROFILE_FACT_EXTRACTOR_PROMPT_VERSION = (
    "openai-research-selected-profile-fact-extractor-v2"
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


class OpenAISelectedProfileProductPositioningFactDraft(OpenAISelectedProfileFactDraft):
    """Provider-only product-positioning draft for one exact owner slot."""

    fact_type: Literal["product_positioning"]
    classification: Literal["quotation_summary"]


class OpenAISelectedProfileCoreExperienceFactDraft(OpenAISelectedProfileFactDraft):
    """Provider-only core-experience draft for one exact owner slot."""

    fact_type: Literal["core_experience"]
    classification: Literal["quotation_summary"]


class OpenAISelectedIgdbProfileFactSlots(ContractModel):
    """Required G4 owner-slot arrays; empty arrays represent zero facts."""

    igdb_summary_product_positioning: tuple[
        OpenAISelectedProfileProductPositioningFactDraft, ...
    ] = Field(max_length=1)
    igdb_summary_core_experience: tuple[
        OpenAISelectedProfileCoreExperienceFactDraft, ...
    ] = Field(max_length=1)
    igdb_storyline_core_experience: tuple[
        OpenAISelectedProfileCoreExperienceFactDraft, ...
    ] = Field(max_length=1)


class OpenAISelectedIgdbProfileFactExtractionContent(ContractModel):
    """Provider-only G4 extraction result."""

    fact_slots: OpenAISelectedIgdbProfileFactSlots


class OpenAISelectedIgdbSteamStoreFactSlots(ContractModel):
    """Required G9B owner-slot arrays; empty arrays represent zero facts."""

    igdb_summary_product_positioning: tuple[
        OpenAISelectedProfileProductPositioningFactDraft, ...
    ] = Field(max_length=1)
    igdb_storyline_core_experience: tuple[
        OpenAISelectedProfileCoreExperienceFactDraft, ...
    ] = Field(max_length=1)
    steam_short_product_positioning: tuple[
        OpenAISelectedProfileProductPositioningFactDraft, ...
    ] = Field(max_length=1)
    steam_about_product_positioning: tuple[
        OpenAISelectedProfileProductPositioningFactDraft, ...
    ] = Field(max_length=2)
    steam_about_core_experience: tuple[
        OpenAISelectedProfileCoreExperienceFactDraft, ...
    ] = Field(max_length=1)


class OpenAISelectedIgdbSteamStoreFactExtractionContent(ContractModel):
    """Provider-only G9B/G9B.2 extraction result."""

    fact_slots: OpenAISelectedIgdbSteamStoreFactSlots


SelectedProfilePresetId = Literal[
    "selected_igdb_profile_v1",
    "selected_igdb_steam_store_v1",
]
SelectedProfileFactExtractionContent = (
    OpenAISelectedIgdbProfileFactExtractionContent
    | OpenAISelectedIgdbSteamStoreFactExtractionContent
)


@dataclass(frozen=True)
class _SelectedProfileFactSlotContract:
    output_slot: str
    owner_key: str
    source_family: str
    source_type: str
    locator: str
    segment_kind: SegmentKind
    fact_type: FactType
    classification: EvidenceClassification = "quotation_summary"


_IGDB_SOURCE = ("identity_official_metadata", "igdb_game_profile")
_STEAM_SOURCE = ("official_product_page", "steam_store_app_page")
_SELECTED_PROFILE_SLOT_CONTRACTS: dict[
    SelectedProfilePresetId, tuple[_SelectedProfileFactSlotContract, ...]
] = {
    "selected_igdb_profile_v1": (
        _SelectedProfileFactSlotContract(
            "igdb_summary_product_positioning",
            "summary.product_positioning",
            *_IGDB_SOURCE,
            IGDB_SUMMARY_LOCATOR,
            "summary",
            "product_positioning",
        ),
        _SelectedProfileFactSlotContract(
            "igdb_summary_core_experience",
            "summary.core_experience",
            *_IGDB_SOURCE,
            IGDB_SUMMARY_LOCATOR,
            "summary",
            "core_experience",
        ),
        _SelectedProfileFactSlotContract(
            "igdb_storyline_core_experience",
            "storyline.core_experience",
            *_IGDB_SOURCE,
            IGDB_STORYLINE_LOCATOR,
            "storyline",
            "core_experience",
        ),
    ),
    "selected_igdb_steam_store_v1": (
        _SelectedProfileFactSlotContract(
            "igdb_summary_product_positioning",
            "summary.product_positioning",
            *_IGDB_SOURCE,
            IGDB_SUMMARY_LOCATOR,
            "summary",
            "product_positioning",
        ),
        _SelectedProfileFactSlotContract(
            "igdb_storyline_core_experience",
            "storyline.core_experience",
            *_IGDB_SOURCE,
            IGDB_STORYLINE_LOCATOR,
            "storyline",
            "core_experience",
        ),
        _SelectedProfileFactSlotContract(
            "steam_short_product_positioning",
            "steam.short.product_positioning",
            *_STEAM_SOURCE,
            STEAM_SHORT_DESCRIPTION_LOCATOR,
            "steam_short_description",
            "product_positioning",
        ),
        _SelectedProfileFactSlotContract(
            "steam_about_product_positioning",
            "steam.about.product_positioning",
            *_STEAM_SOURCE,
            STEAM_ABOUT_TEXT_LOCATOR,
            "steam_about",
            "product_positioning",
        ),
        _SelectedProfileFactSlotContract(
            "steam_about_core_experience",
            "steam.about.core_experience",
            *_STEAM_SOURCE,
            STEAM_ABOUT_TEXT_LOCATOR,
            "steam_about",
            "core_experience",
        ),
    ),
}


def _selected_budget(preset_id: SelectedProfilePresetId) -> ResearchFactBudgetPlanV1:
    if preset_id == "selected_igdb_profile_v1":
        return selected_igdb_profile_budget()
    return selected_igdb_steam_store_budget()


def _selected_content_type(
    preset_id: SelectedProfilePresetId,
) -> (
    type[OpenAISelectedIgdbProfileFactExtractionContent]
    | type[OpenAISelectedIgdbSteamStoreFactExtractionContent]
):
    if preset_id == "selected_igdb_profile_v1":
        return OpenAISelectedIgdbProfileFactExtractionContent
    return OpenAISelectedIgdbSteamStoreFactExtractionContent


def _schema_slot_maxima(
    content_type: type[BaseModel],
) -> dict[str, int]:
    schema = content_type.model_json_schema()
    fact_slots_reference = schema["properties"]["fact_slots"]["$ref"]
    fact_slots_name = fact_slots_reference.rsplit("/", 1)[-1]
    slot_properties = schema["$defs"][fact_slots_name]["properties"]
    return {
        name: int(slot_schema["maxItems"])
        for name, slot_schema in slot_properties.items()
    }


def _validated_selected_contract(
    preset_id: SelectedProfilePresetId,
) -> tuple[
    ResearchFactBudgetPlanV1,
    tuple[_SelectedProfileFactSlotContract, ...],
    type[OpenAISelectedIgdbProfileFactExtractionContent]
    | type[OpenAISelectedIgdbSteamStoreFactExtractionContent],
]:
    plan = _selected_budget(preset_id)
    contracts = _SELECTED_PROFILE_SLOT_CONTRACTS[preset_id]
    content_type = _selected_content_type(preset_id)
    owner_slots = {slot.owner_key: slot for slot in plan.owner_slots}
    expected_maxima: dict[str, int] = {}
    for contract in contracts:
        owner_slot = owner_slots.get(contract.owner_key)
        if (
            owner_slot is None
            or owner_slot.fact_type != contract.fact_type
            or owner_slot.classification != contract.classification
            or contract.locator not in owner_slot.allowed_locators
        ):
            raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
        expected_maxima[contract.output_slot] = owner_slot.maximum
    if _schema_slot_maxima(content_type) != expected_maxima:
        raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
    return plan, contracts, content_type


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


def _serialize_selected_profile_extractor_input(
    research_object: ResearchObject,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    preset_id: SelectedProfilePresetId,
) -> str:
    plan, contracts, _ = _validated_selected_contract(preset_id)
    owner_slots = {slot.owner_key: slot for slot in plan.owner_slots}
    serialized_sources: list[dict[str, object]] = []
    for source in sources:
        record = source.material.source_record
        serialized_segments: list[dict[str, object]] = []
        for segment in source.unstructured_segments:
            segment_contracts = tuple(
                contract
                for contract in contracts
                if (
                    contract.source_family == record.source_family
                    and contract.source_type == record.source_type
                    and contract.locator == segment.locator
                    and contract.segment_kind == segment.segment_kind
                )
            )
            slot_maximum = sum(
                owner_slots[contract.owner_key].maximum
                for contract in segment_contracts
            )
            if (
                not segment_contracts
                or slot_maximum != segment.maximum_facts
                or {contract.fact_type for contract in segment_contracts}
                != set(segment.allowed_fact_types)
                or {contract.classification for contract in segment_contracts}
                != set(segment.allowed_classifications)
            ):
                raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
            serialized_segments.append(
                {
                    "source_id": segment.source_id,
                    "locator": segment.locator,
                    "segment_kind": segment.segment_kind,
                    "text": segment.text,
                    "allowed_fact_types": segment.allowed_fact_types,
                    "allowed_classifications": segment.allowed_classifications,
                    "maximum_facts": segment.maximum_facts,
                    "fact_slots": [
                        {
                            "output_slot": contract.output_slot,
                            "fact_type": contract.fact_type,
                            "classification": contract.classification,
                            "maximum_facts": owner_slots[contract.owner_key].maximum,
                        }
                        for contract in segment_contracts
                    ],
                }
            )
        serialized_sources.append(
            {
                "source_id": record.source_id,
                "source_family": record.source_family,
                "source_type": record.source_type,
                "segments": serialized_segments,
            }
        )
    payload = {
        "research_object": {
            "research_object_id": research_object.research_object_id,
            "title": research_object.title,
            "revision": research_object.revision,
        },
        "selected_preset_id": preset_id,
        "sources": serialized_sources,
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "<untrusted_research_text_segments>\n"
        f"{serialized}\n"
        "</untrusted_research_text_segments>"
    )


def _convert_selected_profile_result(
    parsed: SelectedProfileFactExtractionContent,
    preset_id: SelectedProfilePresetId,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> FactExtractionResult:
    plan, contracts, expected_type = _validated_selected_contract(preset_id)
    if not isinstance(parsed, expected_type):
        raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
    owner_slots = {slot.owner_key: slot for slot in plan.owner_slots}
    flattened: list[FactDraft] = []
    for contract in contracts:
        slot_facts = getattr(parsed.fact_slots, contract.output_slot)
        matching_segments = tuple(
            segment
            for source in sources
            if (
                source.material.source_record.source_family == contract.source_family
                and source.material.source_record.source_type == contract.source_type
            )
            for segment in source.unstructured_segments
            if (
                segment.locator == contract.locator
                and segment.segment_kind == contract.segment_kind
            )
        )
        if slot_facts and len(matching_segments) != 1:
            raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
        expected_reference = (
            SourceReference(
                source_id=matching_segments[0].source_id,
                locator=matching_segments[0].locator,
            )
            if len(matching_segments) == 1
            else None
        )
        owner_slot = owner_slots[contract.owner_key]
        for fact in slot_facts:
            if (
                expected_reference is None
                or fact.source_references != (expected_reference,)
                or fact.fact_type != owner_slot.fact_type
                or fact.classification != owner_slot.classification
            ):
                raise ProviderExecutionError(_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE)
            flattened.append(FactDraft.model_validate(fact.model_dump(mode="python")))
    return FactExtractionResult(facts=tuple(flattened))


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

    def __init__(
        self,
        client: OpenAIClient,
        model: str,
        *,
        preset_id: SelectedProfilePresetId,
    ) -> None:
        self._client = client
        self._model = model
        self._preset_id = preset_id
        _, _, self._content_type = _validated_selected_contract(preset_id)
        self._instructions = _load_prompt("fact_extractor_selected_profile_v2.txt")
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
            input_text=_serialize_selected_profile_extractor_input(
                research_object,
                sources,
                self._preset_id,
            ),
            text_format=self._content_type,
            expected_type=self._content_type,
            stage="fact-extraction",
            validation_error_message=_FACT_EXTRACTION_OUTPUT_INVALID_MESSAGE,
        )
        return _convert_selected_profile_result(
            parsed,
            self._preset_id,
            sources,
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
