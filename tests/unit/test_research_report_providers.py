"""Provider boundary tests for bounded automatic-report stages."""

import hashlib
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel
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
    OpenAIResearchReportSynthesizer,
    OpenAIStructuredFactExtractor,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    validate_fact_extraction,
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
        return FakeParsedResponse(self.outputs.pop(0))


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
    assert second["text_format"] is ReportSynthesisContent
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
        synthesizer.metadata.prompt_version == "openai-research-report-synthesizer-v2"
    )


def test_report_synthesizer_prompt_assets_and_internal_schema_are_aligned() -> None:
    prompt_root = resources.files(
        "game_market_intel.research_reports.providers.prompts"
    )
    v1_prompt = prompt_root.joinpath("report_synthesizer_v1.txt")
    v2_prompt = prompt_root.joinpath("report_synthesizer_v2.txt")

    assert hashlib.sha256(v1_prompt.read_bytes()).hexdigest() == (
        "8428e567f7cff8fc4dbec14c443a0bbc89fa4320ea2962a51b25a9cd84e55eac"
    )
    v2_text = v2_prompt.read_text(encoding="utf-8")
    assert 'assign importance="primary" to 1-5 claims' in v2_text
    assert "Mark every remaining claim" in v2_text
    assert 'importance="supporting"' in v2_text
    assert "do not invent a claim" in v2_text
    assert "fail-closed validation to reject it" in v2_text

    schema = ReportSynthesisContent.model_json_schema()
    description = schema["properties"]["sections"]["description"]
    assert isinstance(description, str)
    assert "Exactly twelve sections in the supplied order" in description
    assert "1-5 must be primary" in description
    assert "all remaining claims must be supporting" in description
    assert "cannot be used to manufacture primary claims" in description


def test_openai_parse_errors_are_sanitized_and_never_fall_back() -> None:
    research_object, materials = load_normalized()
    extractor = OpenAIStructuredFactExtractor(RaisingOpenAIClient(), "bounded-model")

    with pytest.raises(ProviderExecutionError) as error:
        extractor.extract(research_object, materials)

    assert "credential-marker" not in str(error.value)
    assert "raw-provider-payload" not in str(error.value)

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
