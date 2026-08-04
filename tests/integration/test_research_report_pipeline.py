"""End-to-end automatic-report foundation tests over checked-in inputs."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.routing import APIRoute
from pydantic import BaseModel

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_report_examples import get_research_report_example
from game_market_intel.research_reports.export import (
    ResearchReportExportError,
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ClaimDraft,
    FactExtractionContent,
    ProviderStageMetadata,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchObject,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.providers.fixture import (
    FixtureResearchReportSynthesizer,
    FixtureStructuredFactExtractor,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIReportSynthesisContent,
)
from game_market_intel.research_reports.report import _escape_markdown
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
)

ROOT = Path(__file__).resolve().parents[2]

EXPECTED_SECTION_IDS = (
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
)
EXPECTED_TOP_LEVEL_KEYS = {
    "schema_version",
    "report_contract_version",
    "report_id",
    "research_object",
    "source_records",
    "structured_facts",
    "report_claims",
    "sections",
    "top_finding_claim_ids",
    "claim_evidence_audit",
    "provider_metadata",
    "generated_at",
    "markdown",
}
ID_PATTERNS = {
    "report_id": re.compile(r"^report-[0-9a-f]{12}$"),
    "research_object_id": re.compile(r"^game-[0-9a-f]{12}$"),
    "source_id": re.compile(r"^src-[0-9a-f]{12}$"),
    "fact_id": re.compile(r"^fact-[0-9a-f]{12}$"),
    "claim_id": re.compile(r"^claim-[0-9a-f]{12}$"),
}


class FailingExtractor:
    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="mock",
            model="failing-fixture",
            prompt_version="failing-fixture-v1",
            mode="offline",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        del research_object, sources
        raise ProviderExecutionError("Bounded extraction failed.")


class UnexpectedFailingExtractor(FailingExtractor):
    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        del research_object, sources
        raise RuntimeError("credential-marker raw packet")


class ParsedResponse:
    def __init__(self, output: object | None) -> None:
        self._output = output

    @property
    def output_parsed(self) -> object | None:
        return self._output


class SequentialResponses:
    def __init__(self, outputs: list[object]) -> None:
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
    ) -> ParsedResponse:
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
            return ParsedResponse(None)
        payload = (
            output.model_dump(mode="python")
            if isinstance(output, BaseModel)
            else output
        )
        return ParsedResponse(text_format.model_validate(payload))


class SequentialOpenAIClient:
    def __init__(self, outputs: list[object]) -> None:
        self._responses = SequentialResponses(outputs)

    @property
    def responses(self) -> SequentialResponses:
        return self._responses


class CountingExtractor:
    def __init__(self) -> None:
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-fact-extractor-v1",
            mode="online",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        del research_object, sources
        self.calls += 1
        example = get_research_report_example("synthetic-foundation")
        return FactExtractionContent.model_validate_json(
            example.fact_extraction_fixture_path.read_text(encoding="utf-8")
        )


class CountingSynthesizer:
    def __init__(self, output: ReportSynthesisContent) -> None:
        self.output = output
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-report-synthesizer-v4",
            mode="online",
        )

    def synthesize(
        self,
        research_object: ResearchObject,
        source_records: Any,
        facts: Any,
        section_contract: Any,
    ) -> ReportSynthesisContent:
        del research_object, source_records, facts, section_contract
        self.calls += 1
        return self.output


def _synthesis_with_primary_count(primary_count: int) -> ReportSynthesisContent:
    example = get_research_report_example("synthetic-foundation")
    base = ReportSynthesisContent.model_validate_json(
        example.report_synthesis_fixture_path.read_text(encoding="utf-8")
    )
    remaining = primary_count
    sections: list[ReportSectionDraft] = []
    for section in base.sections:
        claims: list[ClaimDraft] = []
        for claim in section.claims:
            importance = "primary" if remaining else "supporting"
            if remaining:
                remaining -= 1
            claims.append(claim.model_copy(update={"importance": importance}))
        sections.append(section.model_copy(update={"claims": tuple(claims)}))
    if remaining:
        raise ValueError("fixture does not contain enough claims")
    return ReportSynthesisContent(sections=tuple(sections))


def _provider_synthesis_payload(
    content: ReportSynthesisContent,
) -> dict[str, Any]:
    payload = content.model_dump(mode="python")
    primary_claim_keys: list[str] = []
    for section in payload["sections"]:
        section_key = section["section_id"].replace("_", "-")
        for index, claim in enumerate(section["claims"], start=1):
            claim_key = f"draft-{section_key}-{index}"
            importance = claim.pop("importance")
            claim["claim_key"] = claim_key
            if importance == "primary":
                primary_claim_keys.append(claim_key)
    payload["primary_claim_keys"] = primary_claim_keys
    return payload


def _retain_resolvable_primary_keys(payload: dict[str, Any]) -> None:
    claim_keys = {
        claim["claim_key"]
        for section in payload["sections"]
        for claim in section["claims"]
    }
    payload["primary_claim_keys"] = [
        key for key in payload["primary_claim_keys"] if key in claim_keys
    ]


def _offline_settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )


def _run_fixed() -> tuple[dict[str, Any], str]:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=_offline_settings(),
        clock=lambda: datetime(2026, 8, 1, 0, 0, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )
    payload = json.loads(result.json_export)
    assert isinstance(payload, dict)
    return payload, result.markdown


def test_full_fixture_pipeline_publishes_exact_isolated_contract() -> None:
    payload, markdown = _run_fixed()

    assert set(payload) == EXPECTED_TOP_LEVEL_KEYS
    assert payload["schema_version"] == "automatic_research_report_v1"
    assert payload["report_contract_version"] == "general_game_report_v1"
    assert payload["report_id"] == "report-0123456789ab"
    assert payload["generated_at"] == "2026-08-01T00:00:00Z"
    assert payload["markdown"] == markdown
    assert markdown.endswith("\n")
    assert not markdown.endswith("\n\n")
    serialized = result_text(payload, markdown)
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" not in serialized
    assert "content_text" not in json.dumps(payload, ensure_ascii=False)
    assert "OPENAI_API_KEY" not in serialized
    assert "credential-placeholder" not in serialized
    assert str(ROOT) not in serialized
    assert len(payload["source_records"]) == 6
    assert len(payload["structured_facts"]) == 16
    assert len(payload["report_claims"]) == 12
    assert len(payload["sections"]) == 12
    assert len(payload["top_finding_claim_ids"]) == 4
    assert len(payload["claim_evidence_audit"]) == 12


def test_public_automatic_report_schema_hashes_and_statuses_remain_stable() -> None:
    expected_hashes: tuple[tuple[type[BaseModel], str], ...] = (
        (
            AutomaticResearchReportExport,
            "15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671",
        ),
        (
            ReportSynthesisContent,
            "664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc",
        ),
    )
    for model, expected_hash in expected_hashes:
        canonical_schema = json.dumps(
            model.model_json_schema(),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        assert hashlib.sha256(canonical_schema).hexdigest() == expected_hash

    synthesis_schema = ReportSynthesisContent.model_json_schema()
    sections = synthesis_schema["properties"]["sections"]
    assert sections["minItems"] == sections["maxItems"] == 12
    assert synthesis_schema["$defs"]["ReportSectionDraft"]["properties"]["status"][
        "enum"
    ] == [
        "available",
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    ]


def result_text(payload: dict[str, Any], markdown: str) -> str:
    return json.dumps(payload, ensure_ascii=False) + markdown


def test_fixed_sample_document_is_exactly_synchronized() -> None:
    _, markdown = _run_fixed()
    sample = (ROOT / "docs" / "sample_automatic_research_report.md").read_text(
        encoding="utf-8"
    )

    assert sample == markdown
    assert "synthetic checked-in G1 foundation output" in sample
    assert "not live research" in sample
    assert "not representative market evidence" in sample


def test_openai_pipeline_uses_exactly_two_calls_without_raw_synthesis_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructor_calls = 0

    def fail_openai(**_kwargs: object) -> None:
        nonlocal constructor_calls
        constructor_calls += 1
        raise AssertionError("Injected fake client ownership was bypassed.")

    monkeypatch.setattr(
        "game_market_intel.research_reports.providers.factory.OpenAI",
        fail_openai,
    )
    example = get_research_report_example("synthetic-foundation")
    extraction = FactExtractionContent.model_validate_json(
        example.fact_extraction_fixture_path.read_text(encoding="utf-8")
    )
    synthesis = ReportSynthesisContent.model_validate_json(
        example.report_synthesis_fixture_path.read_text(encoding="utf-8")
    )
    client = SequentialOpenAIClient(
        [extraction, _provider_synthesis_payload(synthesis)]
    )
    settings = AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )

    result = run_research_report_example(
        "synthetic-foundation",
        settings=settings,
        openai_client=client,
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )

    assert len(client.responses.calls) == 2
    assert constructor_calls == 0
    extraction_call, synthesis_call = client.responses.calls
    assert extraction_call["model"] == synthesis_call["model"] == "bounded-model"
    assert extraction_call["store"] is synthesis_call["store"] is False
    assert extraction_call["text_format"] is FactExtractionContent
    assert synthesis_call["text_format"] is OpenAIReportSynthesisContent
    assert result.report.provider_metadata.provider == "openai"
    assert result.report.provider_metadata.provider_call_count == 2
    assert (
        result.report.provider_metadata.extractor_prompt_version
        == "openai-research-fact-extractor-v1"
    )
    assert (
        result.report.provider_metadata.synthesizer_prompt_version
        == "openai-research-report-synthesizer-v4"
    )
    assert "The LLM processed only one checked-in bounded source packet" in (
        result.markdown
    )
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" in str(client.responses.calls[0]["input"])
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" not in str(
        client.responses.calls[1]["input"]
    )
    assert "credential-placeholder" not in result.json_export


def test_openai_extraction_failure_never_calls_synthesizer() -> None:
    client = SequentialOpenAIClient([None])
    settings = AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_example(
            "synthetic-foundation",
            settings=settings,
            openai_client=client,
        )

    assert error.value.kind == "provider_execution"
    assert len(client.responses.calls) == 1


def test_shared_pipeline_invalid_section_output_stops_publication() -> None:
    example = get_research_report_example("synthetic-foundation")
    extraction = FactExtractionContent.model_validate_json(
        example.fact_extraction_fixture_path.read_text(encoding="utf-8")
    )
    synthesis = ReportSynthesisContent.model_validate_json(
        example.report_synthesis_fixture_path.read_text(encoding="utf-8")
    )
    invalid_output = _provider_synthesis_payload(synthesis)
    invalid_output["sections"][0]["summary"] = None
    for section_index in (1, 2):
        invalid_output["sections"][section_index]["summary"] = None
        invalid_output["sections"][section_index]["limitation"] = (
            "Synthetic evidence does not support a section claim."
        )
        invalid_output["sections"][section_index]["claims"] = []
    _retain_resolvable_primary_keys(invalid_output)
    assert len(invalid_output["primary_claim_keys"]) == 3
    client = SequentialOpenAIClient([extraction, invalid_output, synthesis])
    settings = AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )
    report_id_calls = 0

    def report_id_factory() -> str:
        nonlocal report_id_calls
        report_id_calls += 1
        return "report-0123456789ab"

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_example(
            "synthetic-foundation",
            settings=settings,
            openai_client=client,
            report_id_factory=report_id_factory,
        )

    assert error.value.kind == "provider_execution"
    assert str(error.value) == (
        "The OpenAI report-synthesis output did not satisfy the required "
        "structured contract."
    )
    assert "summary" not in str(error.value)
    assert "fact-" not in str(error.value)
    assert len(client.responses.calls) == 2
    assert client.responses.calls[0]["text_format"] is FactExtractionContent
    assert client.responses.calls[1]["text_format"] is OpenAIReportSynthesisContent
    assert all(call["store"] is False for call in client.responses.calls)
    assert client.responses.outputs == [synthesis]
    assert report_id_calls == 0


def test_shared_openai_pipeline_publishes_corrected_mixed_sections() -> None:
    example = get_research_report_example("synthetic-foundation")
    extraction = FactExtractionContent.model_validate_json(
        example.fact_extraction_fixture_path.read_text(encoding="utf-8")
    )
    synthesis = ReportSynthesisContent.model_validate_json(
        example.report_synthesis_fixture_path.read_text(encoding="utf-8")
    )
    mixed_output = _provider_synthesis_payload(synthesis)
    unavailable = {
        6: "not_collected",
        7: "not_collected",
        8: "not_collected",
        10: "insufficient_evidence",
    }
    for section_index, status in unavailable.items():
        mixed_output["sections"][section_index]["status"] = status
        mixed_output["sections"][section_index]["summary"] = None
        mixed_output["sections"][section_index]["limitation"] = (
            "The bounded synthetic scope cannot support a section claim."
        )
        mixed_output["sections"][section_index]["claims"] = []
    _retain_resolvable_primary_keys(mixed_output)
    client = SequentialOpenAIClient([extraction, mixed_output])
    settings = AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "credential-placeholder",
        }
    )

    result = run_research_report_example(
        "synthetic-foundation",
        settings=settings,
        openai_client=client,
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )
    payload = json.loads(result.json_export)

    assert len(client.responses.calls) == 2
    assert all(call["store"] is False for call in client.responses.calls)
    assert len(payload["sections"]) == 12
    assert payload["sections"][6]["status"] == "not_collected"
    assert payload["sections"][7]["status"] == "not_collected"
    assert payload["sections"][8]["status"] == "not_collected"
    assert payload["sections"][10]["status"] == "insufficient_evidence"
    assert all(payload["sections"][index]["claim_ids"] == [] for index in unavailable)
    assert 1 <= len(payload["top_finding_claim_ids"]) <= 5
    assert len(payload["claim_evidence_audit"]) == len(payload["report_claims"])
    assert payload["markdown"] == result.markdown
    assert result.markdown.endswith("\n")


@pytest.mark.parametrize("primary_count", [0, 6])
def test_shared_pipeline_rejects_invalid_primary_counts_before_publication(
    primary_count: int,
) -> None:
    extractor = CountingExtractor()
    synthesizer = CountingSynthesizer(_synthesis_with_primary_count(primary_count))
    report_id_calls = 0

    def report_id_factory() -> str:
        nonlocal report_id_calls
        report_id_calls += 1
        return "report-0123456789ab"

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_example(
            "synthetic-foundation",
            extractor=extractor,
            synthesizer=synthesizer,
            report_id_factory=report_id_factory,
        )

    assert error.value.kind == "citation_validation"
    assert str(error.value) == (
        "A report must contain between 1 and 5 primary claims; "
        f"received {primary_count}."
    )
    assert extractor.calls == 1
    assert synthesizer.calls == 1
    assert report_id_calls == 0


@pytest.mark.parametrize("primary_count", [1, 5])
def test_shared_pipeline_publishes_valid_primary_count_boundaries(
    primary_count: int,
) -> None:
    extractor = CountingExtractor()
    synthesizer = CountingSynthesizer(_synthesis_with_primary_count(primary_count))

    result = run_research_report_example(
        "synthetic-foundation",
        extractor=extractor,
        synthesizer=synthesizer,
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )
    payload = json.loads(result.json_export)

    assert extractor.calls == 1
    assert synthesizer.calls == 1
    assert result.report.provider_metadata.provider_call_count == 2
    assert (
        result.report.provider_metadata.synthesizer_prompt_version
        == "openai-research-report-synthesizer-v4"
    )
    assert len(payload["top_finding_claim_ids"]) == primary_count
    assert len(set(payload["top_finding_claim_ids"])) == primary_count
    assert any(
        claim["importance"] == "supporting" for claim in payload["report_claims"]
    )
    assert len(payload["claim_evidence_audit"]) == len(payload["report_claims"])
    assert result.markdown.endswith("\n")
    assert payload["markdown"] == result.markdown


def test_markdown_escaping_is_deterministic() -> None:
    assert _escape_markdown("A *B* | [C] #1") == r"A \*B\* \| \[C\] \#1"


def test_report_sections_top_findings_and_audit_preserve_validated_order() -> None:
    payload, markdown = _run_fixed()
    sections = payload["sections"]
    section_ids = tuple(section["section_id"] for section in sections)
    assert section_ids == EXPECTED_SECTION_IDS
    assert sections[-1]["status"] == "conflicting_sources"
    assert sections[-1]["claim_ids"] == []

    claims = payload["report_claims"]
    primary_ids = tuple(
        claim["claim_id"] for claim in claims if claim["importance"] == "primary"
    )
    assert tuple(payload["top_finding_claim_ids"]) == primary_ids
    assert [row["claim_id"] for row in payload["claim_evidence_audit"]] == [
        claim["claim_id"] for claim in claims
    ]

    section_headings = [
        markdown.index(f"## {section['title']}") for section in sections
    ]
    assert section_headings == sorted(section_headings)
    assert markdown.index("## Top findings") < section_headings[0]
    assert markdown.index("## Claim-to-fact citation audit") > section_headings[-1]
    assert "Section status: `conflicting_sources`" in markdown
    assert "- Limitation: The packet is wholly synthetic" in markdown


def test_export_ids_and_relationships_are_complete_and_prefix_typed() -> None:
    payload, _ = _run_fixed()
    research_object_id = payload["research_object"]["research_object_id"]
    assert ID_PATTERNS["report_id"].fullmatch(payload["report_id"])
    assert ID_PATTERNS["research_object_id"].fullmatch(research_object_id)

    sources = {item["source_id"]: item for item in payload["source_records"]}
    facts = {item["fact_id"]: item for item in payload["structured_facts"]}
    claims = {item["claim_id"]: item for item in payload["report_claims"]}
    assert all(ID_PATTERNS["source_id"].fullmatch(value) for value in sources)
    assert all(ID_PATTERNS["fact_id"].fullmatch(value) for value in facts)
    assert all(ID_PATTERNS["claim_id"].fullmatch(value) for value in claims)

    for source in sources.values():
        assert source["research_object_id"] == research_object_id
        assert source["research_object_revision"] == 1
    for fact in facts.values():
        assert fact["research_object_id"] == research_object_id
        assert all(
            reference["source_id"] in sources for reference in fact["source_references"]
        )
    for claim in claims.values():
        assert claim["research_object_id"] == research_object_id
        assert all(fact_id in facts for fact_id in claim["fact_ids"])

    for row in payload["claim_evidence_audit"]:
        claim = claims[row["claim_id"]]
        assert row["section_id"] == claim["section_id"]
        assert row["resolved_fact_ids"] == claim["fact_ids"]
        expected_sources: list[str] = []
        for fact_id in claim["fact_ids"]:
            for reference in facts[fact_id]["source_references"]:
                if reference["source_id"] not in expected_sources:
                    expected_sources.append(reference["source_id"])
        assert row["resolved_source_ids"] == expected_sources


@pytest.mark.parametrize("mutation", ["audit", "sections", "top_findings"])
def test_publication_boundary_rejects_tampered_relationships(mutation: str) -> None:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=_offline_settings(),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )
    payload = result.report.model_dump(mode="json")
    if mutation == "audit":
        payload["claim_evidence_audit"][0]["resolved_source_ids"] = [
            payload["source_records"][-1]["source_id"]
        ]
    elif mutation == "sections":
        payload["sections"][0], payload["sections"][1] = (
            payload["sections"][1],
            payload["sections"][0],
        )
    elif mutation == "top_findings":
        payload["top_finding_claim_ids"] = list(
            reversed(payload["top_finding_claim_ids"])
        )
    tampered = AutomaticResearchReportExport.model_validate(payload)

    with pytest.raises(ResearchReportExportError):
        render_automatic_research_report_json(tampered)


def test_fixture_metadata_discloses_zero_calls_and_no_live_research() -> None:
    payload, markdown = _run_fixed()

    assert payload["provider_metadata"] == {
        "provider": "mock",
        "mode": "offline",
        "extractor_model": "checked-in-fact-fixture-v1",
        "extractor_prompt_version": "fixture-fact-extractor-v1",
        "synthesizer_model": "checked-in-report-fixture-v1",
        "synthesizer_prompt_version": "fixture-report-synthesizer-v1",
        "provider_call_count": 0,
    }
    assert "No live source acquisition" in markdown
    assert "no live model call" in markdown
    assert "not representative market evidence" in markdown
    assert "final GTM strategy" in markdown


def test_pipeline_errors_are_typed_sanitized_and_publish_nothing() -> None:
    example = get_research_report_example("synthetic-foundation")
    synthesizer = FixtureResearchReportSynthesizer(
        example.report_synthesis_fixture_path
    )

    with pytest.raises(ResearchReportPipelineError) as provider_error:
        run_research_report_example(
            "synthetic-foundation",
            extractor=FailingExtractor(),
            synthesizer=synthesizer,
        )
    assert provider_error.value.kind == "provider_execution"

    with pytest.raises(ResearchReportPipelineError) as internal_error:
        run_research_report_example(
            "synthetic-foundation",
            extractor=UnexpectedFailingExtractor(),
            synthesizer=synthesizer,
        )
    assert internal_error.value.kind == "unknown_internal"
    assert "credential-marker" not in str(internal_error.value)
    assert "raw packet" not in str(internal_error.value)

    with pytest.raises(ResearchReportPipelineError) as config_error:
        run_research_report_example(
            "synthetic-foundation",
            extractor=FixtureStructuredFactExtractor(
                example.fact_extraction_fixture_path
            ),
        )
    assert config_error.value.kind == "provider_configuration"


def test_invalid_report_identity_and_timestamp_fail_before_publication() -> None:
    with pytest.raises(ResearchReportPipelineError) as id_error:
        run_research_report_example(
            "synthetic-foundation",
            settings=_offline_settings(),
            report_id_factory=lambda: "report-invalid",
        )
    assert id_error.value.kind == "invalid_export"

    with pytest.raises(ResearchReportPipelineError) as time_error:
        run_research_report_example(
            "synthetic-foundation",
            settings=_offline_settings(),
            clock=lambda: datetime(2026, 8, 1),
        )
    assert time_error.value.kind == "invalid_export"


def test_unknown_example_is_safe_input_validation_failure() -> None:
    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_example(
            "missing-example",
            settings=_offline_settings(),
        )

    assert error.value.kind == "input_validation"
    assert "missing-example" not in str(error.value)
    assert "checked-in research packet" in str(error.value)


def test_backend_has_exactly_sixteen_method_path_operations() -> None:
    backend = create_app(settings=_offline_settings())
    operations = {
        (method, route.path)
        for route in backend.routes
        if isinstance(route, APIRoute)
        for method in (route.methods or ())
    }

    assert operations == {
        ("GET", "/api/health"),
        ("GET", "/api/examples"),
        ("POST", "/api/examples/{example_id}/run"),
        ("POST", "/api/custom/preview"),
        ("POST", "/api/custom/run"),
        ("POST", "/api/source-candidates/steam-news/fetch"),
        ("POST", "/api/game-identities/resolve"),
        ("POST", "/api/game-identities/wikidata/resolve"),
        ("POST", "/api/projects"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
        ("DELETE", "/api/projects/{project_id}"),
        ("GET", "/api/research-report-examples"),
        ("POST", "/api/research-report-examples/{example_id}/run"),
        ("POST", "/api/research-reports/igdb-game-profile"),
    }
