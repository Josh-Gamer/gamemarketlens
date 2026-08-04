"""Provider boundary tests for bounded automatic-report stages."""

import hashlib
import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from openai import OpenAIError
from pydantic import BaseModel, ValidationError
from pytest import MonkeyPatch
from research_report_test_support import (
    build_validated_contracts,
    load_extraction,
    load_normalized,
    load_synthesis,
)

from game_market_intel.config import AppSettings
from game_market_intel.llm.base import (
    ProviderConfigurationError,
    ProviderExecutionError,
)
from game_market_intel.research_report_examples import get_research_report_example
from game_market_intel.research_reports.models import (
    FactExtractionContent,
    ReportSynthesisContent,
)
from game_market_intel.research_reports.providers.factory import (
    create_research_report_providers,
)
from game_market_intel.research_reports.providers.fixture import (
    FixtureResearchReportSynthesizer,
    FixtureStructuredFactExtractor,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIAvailableReportSectionDraft,
    OpenAIReportSynthesisContent,
    OpenAIResearchReportSynthesizer,
    OpenAIStructuredFactExtractor,
    OpenAIUnavailableReportSectionDraft,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    validate_fact_extraction,
    validate_report_synthesis,
)


class FakeParsedResponse:
    def __init__(self, parsed: object | None) -> None:
        self._parsed = parsed

    @property
    def output_parsed(self) -> object | None:
        return self._parsed


class FakeResponses:
    def __init__(self, outputs: list[object | None]) -> None:
        self.outputs = outputs
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> FakeParsedResponse:
        self.calls.append(
            {
                "model": model,
                "instructions": instructions,
                "input": input,
                "text_format": text_format,
                "store": store,
            }
        )
        output = self.outputs.pop(0)
        if output is None:
            return FakeParsedResponse(None)
        payload = (
            output.model_dump(mode="python")
            if isinstance(output, BaseModel)
            else output
        )
        return FakeParsedResponse(text_format.model_validate(payload))


class FakeOpenAIClient:
    def __init__(self, outputs: list[object | None]) -> None:
        self._responses = FakeResponses(outputs)

    @property
    def responses(self) -> FakeResponses:
        return self._responses


class RaisingResponses(FakeResponses):
    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> FakeParsedResponse:
        del model, instructions, input, text_format, store
        raise RuntimeError("credential-marker raw-provider-payload")


class RaisingOpenAIClient(FakeOpenAIClient):
    def __init__(self) -> None:
        self._responses = RaisingResponses([])


class OpenAIErrorResponses(FakeResponses):
    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> FakeParsedResponse:
        del model, instructions, input
        self.calls.append({"text_format": text_format, "store": store})
        raise OpenAIError("credential-marker raw-openai-error")


class OpenAIErrorClient(FakeOpenAIClient):
    def __init__(self) -> None:
        self._responses = OpenAIErrorResponses([])


class ValidationRaisingResponses(FakeResponses):
    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> FakeParsedResponse:
        del model, instructions, input, text_format, store
        FactExtractionContent.model_validate({"facts": []})
        raise AssertionError("unreachable")


class ValidationRaisingOpenAIClient(FakeOpenAIClient):
    def __init__(self) -> None:
        self._responses = ValidationRaisingResponses([])


def _settings(payload: dict[str, Any]) -> AppSettings:
    return AppSettings.model_validate(payload)


def test_fixture_providers_are_deterministic_offline_contracts(
    monkeypatch: MonkeyPatch,
) -> None:
    def fail_environment_read(name: str, default: object | None = None) -> object:
        del name, default
        raise AssertionError("fixture provider read the environment")

    monkeypatch.setattr("os.getenv", fail_environment_read)
    example = get_research_report_example("synthetic-foundation")
    research_object, materials = load_normalized()
    extractor = FixtureStructuredFactExtractor(example.fact_extraction_fixture_path)
    synthesizer = FixtureResearchReportSynthesizer(
        example.report_synthesis_fixture_path
    )

    first = extractor.extract(research_object, materials)
    second = extractor.extract(research_object, materials)
    facts = validate_fact_extraction(research_object, materials, first)
    source_records = tuple(material.source_record for material in materials)
    synthesis = synthesizer.synthesize(
        research_object,
        source_records,
        facts,
        GENERAL_REPORT_SECTION_CONTRACT,
    )

    assert first == second == load_extraction()
    assert synthesis == load_synthesis()
    assert extractor.metadata.model == "checked-in-fact-fixture-v1"
    assert extractor.metadata.prompt_version == "fixture-fact-extractor-v1"
    assert synthesizer.metadata.model == "checked-in-report-fixture-v1"
    assert synthesizer.metadata.prompt_version == "fixture-report-synthesizer-v1"
    assert extractor.metadata.mode == synthesizer.metadata.mode == "offline"


def test_fixture_providers_fail_safely_for_malformed_files(tmp_path: Path) -> None:
    malformed = tmp_path / "fixture.json"
    malformed.write_text('{"unexpected": true}', encoding="utf-8")
    research_object, materials = load_normalized()
    source_records = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())

    with pytest.raises(ProviderExecutionError, match="fixture is invalid"):
        FixtureStructuredFactExtractor(malformed).extract(research_object, materials)
    with pytest.raises(ProviderExecutionError, match="fixture is invalid"):
        FixtureResearchReportSynthesizer(malformed).synthesize(
            research_object,
            source_records,
            facts,
            GENERAL_REPORT_SECTION_CONTRACT,
        )


def test_openai_stages_use_strict_parse_once_each_and_separate_raw_content() -> None:
    research_object, materials = load_normalized()
    source_records = tuple(material.source_record for material in materials)
    extraction = load_extraction()
    synthesis = load_synthesis()
    client = FakeOpenAIClient([extraction, synthesis])
    extractor = OpenAIStructuredFactExtractor(client, "bounded-model")
    synthesizer = OpenAIResearchReportSynthesizer(client, "bounded-model")

    parsed_extraction = extractor.extract(research_object, materials)
    facts = validate_fact_extraction(research_object, materials, parsed_extraction)
    parsed_synthesis = synthesizer.synthesize(
        research_object,
        source_records,
        facts,
        GENERAL_REPORT_SECTION_CONTRACT,
    )

    assert parsed_synthesis == synthesis
    assert len(client.responses.calls) == 2
    first, second = client.responses.calls
    assert (
        set(first)
        == set(second)
        == {
            "model",
            "instructions",
            "input",
            "text_format",
            "store",
        }
    )
    assert first["model"] == second["model"] == "bounded-model"
    assert first["store"] is second["store"] is False
    assert first["text_format"] is FactExtractionContent
    assert second["text_format"] is OpenAIReportSynthesisContent
    assert "<untrusted_research_source_packet>" in str(first["input"])
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" in str(first["input"])
    assert "<validated_research_facts>" in str(second["input"])
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" not in str(second["input"])
    assert '"content_text"' not in str(second["input"])
    assert facts[0].fact_id in str(second["input"])
    assert "untrusted data" in str(first["instructions"]).lower()
    synthesis_instructions = str(second["instructions"])
    assert "chain of thought" in synthesis_instructions.lower()
    assert 'assign importance="primary" to 1-5 claims' in synthesis_instructions
    assert 'importance="supporting"' in synthesis_instructions
    assert "do not invent a claim" in synthesis_instructions
    assert "satisfy the minimum" in synthesis_instructions
    for material in materials:
        assert material.source_record.source_id in str(first["input"])
    assert extractor.metadata.prompt_version == "openai-research-fact-extractor-v1"
    assert (
        synthesizer.metadata.prompt_version == "openai-research-report-synthesizer-v3"
    )


def test_report_synthesizer_prompt_assets_and_internal_schema_are_aligned() -> None:
    prompt_root = resources.files(
        "game_market_intel.research_reports.providers.prompts"
    )
    fact_v1_prompt = prompt_root.joinpath("fact_extractor_v1.txt")
    v1_prompt = prompt_root.joinpath("report_synthesizer_v1.txt")
    v2_prompt = prompt_root.joinpath("report_synthesizer_v2.txt")
    v3_prompt = prompt_root.joinpath("report_synthesizer_v3.txt")

    assert hashlib.sha256(fact_v1_prompt.read_bytes()).hexdigest() == (
        "931951898d2d299e9c3487c021f4015136702690278038834d46b2508fead169"
    )
    assert hashlib.sha256(v1_prompt.read_bytes()).hexdigest() == (
        "8428e567f7cff8fc4dbec14c443a0bbc89fa4320ea2962a51b25a9cd84e55eac"
    )
    assert hashlib.sha256(v2_prompt.read_bytes()).hexdigest() == (
        "c8dd643c4c2ea79732d4c44f253ad8f81a78242a7b7f61d50db225a0f50eeaa6"
    )
    assert hashlib.sha256(v3_prompt.read_bytes()).hexdigest() == (
        "0370d8b6cc44c0517aa65eabf6ae596150eda769a27e52de01385b68dd434672"
    )
    v3_text = v3_prompt.read_text(encoding="utf-8")
    assert 'importance="primary" to 1-5 claims' in v3_text
    assert "Mark every remaining claim" in v3_text
    assert 'importance="supporting"' in v3_text
    assert "do not invent a claim, summary, limitation" in v3_text
    assert "fail-closed validation to reject it" in v3_text
    assert 'For status="available"' in v3_text
    assert "at least one claim" in v3_text
    assert "provide zero claims and a nonempty limitation" in v3_text
    assert "one-source game-profile run" in v3_text
    assert "Use insufficient_evidence" in v3_text
    assert "Use source_unavailable only" in v3_text
    assert "Use conflicting_sources only" in v3_text

    public_schema = ReportSynthesisContent.model_json_schema()
    description = public_schema["properties"]["sections"]["description"]
    assert isinstance(description, str)
    assert "Exactly twelve sections in the supplied order" in description
    assert "1-5 must be primary" in description
    assert "all remaining claims must be supporting" in description
    assert "cannot be used to manufacture primary claims" in description


def _schema_keyword_counts(value: object) -> dict[str, int]:
    counts: dict[str, int] = {}
    if isinstance(value, dict):
        for key, child in value.items():
            counts[key] = counts.get(key, 0) + 1
            for child_key, count in _schema_keyword_counts(child).items():
                counts[child_key] = counts.get(child_key, 0) + count
    elif isinstance(value, list):
        for child in value:
            for child_key, count in _schema_keyword_counts(child).items():
                counts[child_key] = counts.get(child_key, 0) + count
    return counts


def _assert_strict_object_contracts(value: object) -> None:
    if isinstance(value, dict):
        properties = value.get("properties")
        if properties is not None:
            assert value.get("type") == "object"
            assert isinstance(properties, dict)
            assert value.get("additionalProperties") is False
            assert set(value.get("required", [])) == set(properties)
        for child in value.values():
            _assert_strict_object_contracts(child)
    elif isinstance(value, list):
        for child in value:
            _assert_strict_object_contracts(child)


def _schema_property_count(value: object) -> int:
    if isinstance(value, dict):
        own_properties = value.get("properties", {})
        count = len(own_properties) if isinstance(own_properties, dict) else 0
        return count + sum(_schema_property_count(child) for child in value.values())
    if isinstance(value, list):
        return sum(_schema_property_count(child) for child in value)
    return 0


def _schema_string_budget(value: object) -> int:
    if isinstance(value, dict):
        total = 0
        for key in ("properties", "$defs"):
            names = value.get(key)
            if isinstance(names, dict):
                total += sum(len(name) for name in names)
        enum = value.get("enum")
        if isinstance(enum, list):
            total += sum(len(item) for item in enum if isinstance(item, str))
        constant = value.get("const")
        if isinstance(constant, str):
            total += len(constant)
        return total + sum(_schema_string_budget(child) for child in value.values())
    if isinstance(value, list):
        return sum(_schema_string_budget(child) for child in value)
    return 0


def _schema_max_object_depth(schema: dict[str, Any]) -> int:
    definitions = schema["$defs"]

    def visit(
        value: object,
        object_depth: int,
        active_references: frozenset[str],
    ) -> int:
        if not isinstance(value, dict):
            return object_depth
        reference = value.get("$ref")
        if isinstance(reference, str) and reference.startswith("#/$defs/"):
            name = reference.rsplit("/", 1)[-1]
            if name in active_references:
                return object_depth
            return visit(
                definitions[name],
                object_depth,
                active_references | {name},
            )
        next_depth = object_depth + int(
            value.get("type") == "object" or "properties" in value
        )
        children: list[object] = []
        properties = value.get("properties")
        if isinstance(properties, dict):
            children.extend(properties.values())
        items = value.get("items")
        if items is not None:
            children.append(items)
        for keyword in ("anyOf", "oneOf"):
            branches = value.get(keyword)
            if isinstance(branches, list):
                children.extend(branches)
        return max(
            [next_depth]
            + [visit(child, next_depth, active_references) for child in children]
        )

    return visit(schema, 0, frozenset())


def test_provider_only_synthesis_schema_uses_supported_nested_anyof() -> None:
    schema = OpenAIReportSynthesisContent.model_json_schema()
    sections = schema["properties"]["sections"]
    items = sections["items"]
    available = schema["$defs"][OpenAIAvailableReportSectionDraft.__name__]
    unavailable = schema["$defs"][OpenAIUnavailableReportSectionDraft.__name__]
    counts = _schema_keyword_counts(schema)

    assert schema["type"] == "object"
    assert "oneOf" not in schema and "anyOf" not in schema
    assert schema["additionalProperties"] is False
    assert sections["minItems"] == sections["maxItems"] == 12
    assert items["anyOf"] == [
        {"$ref": "#/$defs/OpenAIAvailableReportSectionDraft"},
        {"$ref": "#/$defs/OpenAIUnavailableReportSectionDraft"},
    ]
    assert counts.get("oneOf", 0) == 0
    assert counts.get("discriminator", 0) == 0
    for keyword in (
        "allOf",
        "not",
        "dependentRequired",
        "dependentSchemas",
        "if",
        "then",
        "else",
    ):
        assert counts.get(keyword, 0) == 0

    required = {"section_id", "status", "summary", "limitation", "claims"}
    assert set(available["required"]) == required
    assert available["properties"]["status"]["const"] == "available"
    assert available["properties"]["summary"]["type"] == "string"
    assert available["properties"]["summary"]["minLength"] == 1
    assert available["properties"]["claims"]["minItems"] == 1
    assert available["properties"]["claims"]["maxItems"] == 48
    assert any(
        branch.get("type") == "null"
        for branch in available["properties"]["limitation"]["anyOf"]
    )

    assert set(unavailable["required"]) == required
    assert set(unavailable["properties"]["status"]["enum"]) == {
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    }
    assert any(
        branch.get("type") == "null"
        for branch in unavailable["properties"]["summary"]["anyOf"]
    )
    assert unavailable["properties"]["limitation"]["type"] == "string"
    assert unavailable["properties"]["limitation"]["minLength"] == 1
    assert unavailable["properties"]["claims"]["maxItems"] == 0

    _assert_strict_object_contracts(schema)
    assert _schema_property_count(schema) <= 5000
    assert _schema_string_budget(schema) <= 120_000
    assert _schema_max_object_depth(schema) <= 10
    assert len(json.dumps(schema, ensure_ascii=False).encode("utf-8")) < 120_000
    assert "$recursiveRef" not in str(schema)


def _provider_synthesis_payload() -> dict[str, Any]:
    return load_synthesis().model_dump(mode="python")


@pytest.mark.parametrize(
    ("case", "summary", "clear_claims", "limitation"),
    [
        ("null_summary_with_claims", None, False, None),
        (
            "empty_claims_with_limitation",
            "Synthetic bounded section summary.",
            True,
            "Synthetic evidence does not support a section claim.",
        ),
        ("null_summary_empty_claims", None, True, None),
    ],
)
def test_provider_schema_rejects_invalid_available_section_shapes_once(
    case: str,
    summary: str | None,
    clear_claims: bool,
    limitation: str | None,
) -> None:
    research_object, materials = load_normalized()
    source_records = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    payload = _provider_synthesis_payload()
    first_section = payload["sections"][0]
    first_section["summary"] = summary
    first_section["limitation"] = limitation
    if clear_claims:
        first_section["claims"] = []
    client = FakeOpenAIClient([payload])
    synthesizer = OpenAIResearchReportSynthesizer(client, "bounded-model")

    with pytest.raises(ProviderExecutionError) as error:
        synthesizer.synthesize(
            research_object,
            source_records,
            facts,
            GENERAL_REPORT_SECTION_CONTRACT,
        )

    assert str(error.value) == (
        "The OpenAI report-synthesis output did not satisfy the required "
        "structured contract."
    )
    assert case not in str(error.value)
    assert "fact-" not in str(error.value)
    assert len(client.responses.calls) == 1
    assert client.responses.calls[0]["store"] is False
    assert client.responses.calls[0]["text_format"] is OpenAIReportSynthesisContent
    assert client.responses.outputs == []


def test_provider_schema_rejects_unavailable_status_with_available_shape() -> None:
    payload = _provider_synthesis_payload()
    payload["sections"][0]["status"] = "not_collected"

    with pytest.raises(ValidationError):
        OpenAIReportSynthesisContent.model_validate(payload)


@pytest.mark.parametrize(
    "mutation",
    [
        "claims_present",
        "null_limitation",
        "missing_limitation",
        "available_status_with_unavailable_shape",
    ],
)
def test_provider_schema_rejects_invalid_unavailable_section_shapes(
    mutation: str,
) -> None:
    payload = _provider_synthesis_payload()
    unavailable = payload["sections"][-1]
    if mutation == "claims_present":
        unavailable["claims"] = [payload["sections"][0]["claims"][0]]
    elif mutation == "null_limitation":
        unavailable["limitation"] = None
    elif mutation == "missing_limitation":
        del unavailable["limitation"]
    else:
        unavailable["status"] = "available"

    with pytest.raises(ValidationError):
        OpenAIReportSynthesisContent.model_validate(payload)


@pytest.mark.parametrize("section_index", [0, -1])
def test_provider_schema_forbids_extra_fields_in_both_status_branches(
    section_index: int,
) -> None:
    payload = _provider_synthesis_payload()
    payload["sections"][section_index]["unexpected"] = "synthetic-extra"

    with pytest.raises(ValidationError):
        OpenAIReportSynthesisContent.model_validate(payload)


@pytest.mark.parametrize(
    "status",
    [
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    ],
)
@pytest.mark.parametrize(
    "summary",
    [None, "Validated synthetic evidence records this bounded section limitation."],
)
def test_provider_schema_accepts_valid_mixed_section_status_boundaries(
    status: str,
    summary: str | None,
) -> None:
    research_object, materials = load_normalized()
    source_records = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    payload = _provider_synthesis_payload()
    parsed = OpenAIReportSynthesisContent.model_validate(payload)
    assert isinstance(parsed.sections[0], OpenAIAvailableReportSectionDraft)
    payload["sections"][0]["limitation"] = (
        "Validated synthetic evidence remains bounded."
    )
    unavailable = payload["sections"][-1]
    unavailable["status"] = status
    unavailable["summary"] = summary
    unavailable["limitation"] = "Synthetic evidence cannot support a section claim."
    unavailable["claims"] = []
    parsed = OpenAIReportSynthesisContent.model_validate(payload)
    assert isinstance(parsed.sections[-1], OpenAIUnavailableReportSectionDraft)
    client = FakeOpenAIClient([payload])
    synthesizer = OpenAIResearchReportSynthesizer(client, "bounded-model")

    content = synthesizer.synthesize(
        research_object,
        source_records,
        facts,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    claims, sections = validate_report_synthesis(research_object, facts, content)

    assert isinstance(content, ReportSynthesisContent)
    assert len(sections) == 12
    assert len(claims) == 12
    assert sections[0].status == "available"
    assert sections[0].summary is not None
    assert sections[0].claim_ids
    assert sections[0].limitation is not None
    assert sections[-1].status == status
    assert sections[-1].summary == summary
    assert sections[-1].limitation is not None
    assert sections[-1].claim_ids == ()
    assert len(client.responses.calls) == 1
    assert client.responses.calls[0]["store"] is False


def test_openai_parse_errors_are_sanitized_and_never_fall_back() -> None:
    research_object, materials = load_normalized()
    extractor = OpenAIStructuredFactExtractor(RaisingOpenAIClient(), "bounded-model")

    with pytest.raises(ProviderExecutionError) as error:
        extractor.extract(research_object, materials)

    assert "credential-marker" not in str(error.value)
    assert "raw-provider-payload" not in str(error.value)

    openai_error_client = OpenAIErrorClient()
    openai_error_extractor = OpenAIStructuredFactExtractor(
        openai_error_client,
        "bounded-model",
    )
    with pytest.raises(ProviderExecutionError) as openai_error:
        openai_error_extractor.extract(research_object, materials)
    assert str(openai_error.value) == (
        "The OpenAI fact-extraction request failed safely. "
        "Verify provider access and configuration."
    )
    assert "credential-marker" not in str(openai_error.value)
    assert "raw-openai-error" not in str(openai_error.value)
    assert len(openai_error_client.responses.calls) == 1

    empty_client = FakeOpenAIClient([None])
    empty_extractor = OpenAIStructuredFactExtractor(empty_client, "bounded-model")
    with pytest.raises(ProviderExecutionError, match="valid structured"):
        empty_extractor.extract(research_object, materials)
    assert len(empty_client.responses.calls) == 1

    validation_extractor = OpenAIStructuredFactExtractor(
        ValidationRaisingOpenAIClient(),
        "bounded-model",
    )
    with pytest.raises(ProviderExecutionError) as validation_error:
        validation_extractor.extract(research_object, materials)
    assert "validation" not in str(validation_error.value).lower()
    assert "facts" not in str(validation_error.value).lower()


def test_openai_synthesis_request_errors_are_sanitized_and_never_retry() -> None:
    research_object, materials = load_normalized()
    source_records = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    client = OpenAIErrorClient()
    synthesizer = OpenAIResearchReportSynthesizer(client, "bounded-model")

    with pytest.raises(ProviderExecutionError) as error:
        synthesizer.synthesize(
            research_object,
            source_records,
            facts,
            GENERAL_REPORT_SECTION_CONTRACT,
        )

    assert str(error.value) == (
        "The OpenAI report-synthesis request failed safely. "
        "Verify provider access and configuration."
    )
    assert "credential-marker" not in str(error.value)
    assert "raw-openai-error" not in str(error.value)
    assert client.responses.calls == [
        {"text_format": OpenAIReportSynthesisContent, "store": False}
    ]


def test_factory_defaults_to_mock_independent_of_existing_analysis_provider() -> None:
    example = get_research_report_example("synthetic-foundation")
    settings = _settings(
        {
            "GMI_PROVIDER": "openai",
            "OPENAI_MODEL": "existing-analysis-model",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )

    extractor, synthesizer = create_research_report_providers(settings, example)

    assert extractor.metadata.provider == synthesizer.metadata.provider == "mock"
    assert extractor.metadata.mode == synthesizer.metadata.mode == "offline"


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (
            {
                "GMI_RESEARCH_REPORT_PROVIDER": "openai",
                "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            },
            "OPENAI_API_KEY",
        ),
        (
            {
                "GMI_RESEARCH_REPORT_PROVIDER": "openai",
                "OPENAI_API_KEY": "credential-placeholder",
            },
            "GMI_RESEARCH_REPORT_OPENAI_MODEL",
        ),
        (
            {
                "GMI_RESEARCH_REPORT_PROVIDER": "openai",
                "OPENAI_API_KEY": "credential-placeholder",
                "OPENAI_MODEL": "existing-analysis-model",
            },
            "GMI_RESEARCH_REPORT_OPENAI_MODEL",
        ),
    ],
)
def test_openai_factory_requires_explicit_key_and_research_model(
    payload: dict[str, Any],
    message: str,
) -> None:
    example = get_research_report_example("synthetic-foundation")

    with pytest.raises(ProviderConfigurationError, match=message):
        create_research_report_providers(_settings(payload), example)


def test_openai_factory_constructs_client_with_no_retries(
    monkeypatch: MonkeyPatch,
) -> None:
    example = get_research_report_example("synthetic-foundation")
    captured: dict[str, object] = {}
    client = FakeOpenAIClient([load_extraction(), load_synthesis()])

    def fake_openai(**kwargs: object) -> FakeOpenAIClient:
        captured.update(kwargs)
        return client

    monkeypatch.setattr(
        "game_market_intel.research_reports.providers.factory.OpenAI",
        fake_openai,
    )
    settings = _settings(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )

    extractor, synthesizer = create_research_report_providers(settings, example)

    assert captured == {
        "api_key": "credential-placeholder",
        "timeout": 30.0,
        "max_retries": 0,
    }
    assert extractor.metadata.provider == synthesizer.metadata.provider == "openai"
    assert extractor.metadata.model == synthesizer.metadata.model == "bounded-model"


def test_openai_factory_client_construction_failure_is_sanitized(
    monkeypatch: MonkeyPatch,
) -> None:
    example = get_research_report_example("synthetic-foundation")

    def fail_openai(**kwargs: object) -> None:
        del kwargs
        raise RuntimeError("credential-marker provider-construction-payload")

    monkeypatch.setattr(
        "game_market_intel.research_reports.providers.factory.OpenAI",
        fail_openai,
    )
    settings = _settings(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )

    with pytest.raises(ProviderConfigurationError) as error:
        create_research_report_providers(settings, example)

    assert "credential-marker" not in str(error.value)
    assert "provider-construction-payload" not in str(error.value)


def test_validated_contract_fixture_has_no_raw_source_body_field() -> None:
    _, sources, _, _, _, _ = build_validated_contracts()
    exported = [source.model_dump(mode="json") for source in sources]
    assert all("content_text" not in source for source in exported)
