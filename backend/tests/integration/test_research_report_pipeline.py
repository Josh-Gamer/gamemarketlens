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
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    FactExtractionContent,
    ProviderStageMetadata,
    ReportSynthesisContent,
    ResearchObject,
)
from game_market_intel.research_reports.packets import (
    load_research_source_packet,
    normalize_research_packet,
)
from game_market_intel.research_reports.providers.fixture import (
    FixtureResearchReportSynthesizer,
    FixtureStructuredFactExtractor,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIReportFactSelectionContent,
)
from game_market_intel.research_reports.report import _escape_markdown
from game_market_intel.research_reports.source_projection import (
    GENERIC_BODY_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    build_report_projection_inventory,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    validate_fact_extraction,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
ROOT = BACKEND_ROOT


def _assert_bound_report_selection_format(text_format: object) -> None:
    assert isinstance(text_format, type)
    assert issubclass(text_format, OpenAIReportFactSelectionContent)
    assert text_format is not OpenAIReportFactSelectionContent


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
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        del research_object, sources
        raise ProviderExecutionError("Bounded extraction failed.")


class UnexpectedFailingExtractor(FailingExtractor):
    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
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


def _load_generic_extraction() -> FactExtractionResult:
    example = get_research_report_example("synthetic-foundation")
    content = FactExtractionContent.model_validate_json(
        example.fact_extraction_fixture_path.read_text(encoding="utf-8")
    )
    return FactExtractionResult(
        facts=tuple(
            fact.model_copy(
                update={
                    "source_references": tuple(
                        reference.model_copy(update={"locator": GENERIC_BODY_LOCATOR})
                        for reference in fact.source_references
                    )
                }
            )
            for fact in content.facts
        )
    )


class CountingExtractor:
    def __init__(self, output: FactExtractionResult | None = None) -> None:
        self.calls = 0
        self.output = output

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-unstructured-fact-extractor-v2",
            mode="online",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        del research_object, sources
        self.calls += 1
        if self.output is not None:
            return self.output
        return _load_generic_extraction()


class CountingSynthesizer:
    def __init__(self, output: ReportFactSelectionPlan) -> None:
        self.output = output
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-report-synthesizer-v6",
            mode="online",
        )

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: Any,
    ) -> ReportFactSelectionPlan:
        del research_object, primary_candidates
        self.calls += 1
        return self.output


def _load_selection() -> ReportFactSelectionPlan:
    return ReportFactSelectionPlan(primary_fact_ids=_primary_candidate_ids()[:4])


def _primary_candidate_ids() -> tuple[str, ...]:
    example = get_research_report_example("synthetic-foundation")
    packet = load_research_source_packet(example.source_packet_path)
    research_object, materials = normalize_research_packet(packet)
    extraction = _load_generic_extraction()
    facts = validate_fact_extraction(
        research_object,
        materials,
        FactExtractionContent(facts=extraction.facts),
    )
    inventory = build_report_projection_inventory(
        research_object,
        tuple(material.source_record for material in materials),
        facts,
        example.report_coverage,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    return tuple(candidate.fact_id for candidate in inventory.primary_candidates)


def _selection_with_primary_count(primary_count: int) -> ReportFactSelectionPlan:
    return ReportFactSelectionPlan.model_construct(
        primary_fact_ids=_primary_candidate_ids()[:primary_count]
    )


def _provider_synthesis_payload(
    content: ReportFactSelectionPlan,
) -> dict[str, Any]:
    return content.model_dump(mode="python")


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
    assert len(payload["report_claims"]) == 16
    assert len(payload["sections"]) == 12
    assert len(payload["top_finding_claim_ids"]) == 4
    assert len(payload["claim_evidence_audit"]) == 16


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
    sample = (
        REPOSITORY_ROOT / "docs" / "sample_automatic_research_report.md"
    ).read_text(encoding="utf-8")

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
    extraction = _load_generic_extraction()
    selection = _load_selection()
    client = SequentialOpenAIClient(
        [extraction, _provider_synthesis_payload(selection)]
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
    assert extraction_call["text_format"] is FactExtractionResult
    _assert_bound_report_selection_format(synthesis_call["text_format"])
    assert result.report.provider_metadata.provider == "openai"
    assert result.report.provider_metadata.provider_call_count == 2
    assert (
        result.report.provider_metadata.extractor_prompt_version
        == "openai-research-unstructured-fact-extractor-v2"
    )
    assert (
        result.report.provider_metadata.synthesizer_prompt_version
        == "openai-research-report-synthesizer-v6"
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


def test_shared_pipeline_invalid_selection_output_stops_publication() -> None:
    extraction = _load_generic_extraction()
    selection = _load_selection()
    invalid_output = _provider_synthesis_payload(selection)
    invalid_output["reasoning"] = "Provider prose must never cross this boundary."
    client = SequentialOpenAIClient([extraction, invalid_output, selection])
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
    assert "reasoning" not in str(error.value)
    assert "fact-" not in str(error.value)
    assert len(client.responses.calls) == 2
    assert client.responses.calls[0]["text_format"] is FactExtractionResult
    _assert_bound_report_selection_format(client.responses.calls[1]["text_format"])
    assert all(call["store"] is False for call in client.responses.calls)
    assert client.responses.outputs == [selection]
    assert report_id_calls == 0


def test_shared_openai_selection_uses_the_same_deterministic_public_projector() -> None:
    extraction = _load_generic_extraction()
    selection = _load_selection()
    client = SequentialOpenAIClient([extraction, selection])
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
    facts = {fact["fact_id"]: fact for fact in payload["structured_facts"]}
    claims = {claim["claim_id"]: claim for claim in payload["report_claims"]}

    assert len(client.responses.calls) == 2
    assert all(call["store"] is False for call in client.responses.calls)
    assert len(payload["sections"]) == 12
    assert len(payload["report_claims"]) == 16
    for claim in claims.values():
        assert len(claim["fact_ids"]) == 1
        assert claim["statement"] == facts[claim["fact_ids"][0]]["statement"]
        assert "draft-" not in json.dumps(claim)
    for section in payload["sections"]:
        if section["status"] == "available":
            first_claim = claims[section["claim_ids"][0]]
            assert section["summary"] == first_claim["statement"]
        else:
            assert section["summary"] is None
            assert section["claim_ids"] == []
    assert all(
        claims[claim_id]["section_id"] != "executive_summary"
        for claim_id in payload["top_finding_claim_ids"]
    )
    assert payload["markdown"] == result.markdown
    assert result.markdown.endswith("\n")


@pytest.mark.parametrize("primary_count", [0, 6])
def test_shared_pipeline_rejects_invalid_primary_counts_before_publication(
    primary_count: int,
) -> None:
    extractor = CountingExtractor()
    synthesizer = CountingSynthesizer(_selection_with_primary_count(primary_count))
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

    assert error.value.kind == "provider_execution"
    assert str(error.value) == (
        "The report-synthesis plan did not satisfy the required structured contract."
    )
    assert extractor.calls == 1
    assert synthesizer.calls == 1
    assert report_id_calls == 0


@pytest.mark.parametrize("primary_count", [1, 5])
def test_shared_pipeline_publishes_valid_primary_count_boundaries(
    primary_count: int,
) -> None:
    extractor = CountingExtractor()
    synthesizer = CountingSynthesizer(_selection_with_primary_count(primary_count))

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
        == "openai-research-report-synthesizer-v6"
    )
    assert len(payload["top_finding_claim_ids"]) == primary_count
    assert len(set(payload["top_finding_claim_ids"])) == primary_count
    assert any(
        claim["importance"] == "supporting" for claim in payload["report_claims"]
    )
    assert len(payload["claim_evidence_audit"]) == len(payload["report_claims"])
    assert result.markdown.endswith("\n")
    assert payload["markdown"] == result.markdown


def test_publishable_fact_budget_fails_before_selector_for_zero_and_44() -> None:
    base = _load_generic_extraction()
    conflict = next(fact for fact in base.facts if fact.conflict_group is not None)
    first = base.facts[0]
    forty_four = tuple(
        first.model_copy(
            update={
                "subject": f"Synthetic budget fact {index}",
                "statement": f"Synthetic budget statement {index}.",
            }
        )
        for index in range(44)
    )

    for extraction in (
        FactExtractionResult(facts=(conflict,)),
        FactExtractionResult(facts=forty_four),
    ):
        extractor = CountingExtractor(extraction)
        synthesizer = CountingSynthesizer(_load_selection())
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

        assert error.value.kind == "provider_execution"
        assert str(error.value) == (
            "The fact-extraction output did not satisfy the required structured "
            "contract."
        )
        assert extractor.calls == 1
        assert synthesizer.calls == 0
        assert report_id_calls == 0


def test_markdown_escaping_is_deterministic() -> None:
    assert _escape_markdown("A *B* | [C] #1") == r"A \*B\* \| \[C\] \#1"


def test_report_sections_top_findings_and_audit_preserve_validated_order() -> None:
    payload, markdown = _run_fixed()
    sections = payload["sections"]
    section_ids = tuple(section["section_id"] for section in sections)
    assert section_ids == EXPECTED_SECTION_IDS
    assert sections[10]["status"] == "conflicting_sources"
    assert sections[10]["claim_ids"] == []
    assert sections[-1]["status"] == "available"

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
    assert (
        "- Limitation: Validated facts for Agent summary and next checks "
        "conflict and do not support one publishable conclusion."
    ) in markdown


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
        "synthesizer_model": "checked-in-primary-fact-selection-fixture-v3",
        "synthesizer_prompt_version": "fixture-primary-fact-selector-v3",
        "provider_call_count": 0,
    }
    assert "No live source acquisition" in markdown
    assert "no live model call" in markdown
    assert "not representative market evidence" in markdown
    assert "final GTM strategy" in markdown


def test_pipeline_errors_are_typed_sanitized_and_publish_nothing() -> None:
    example = get_research_report_example("synthetic-foundation")
    synthesizer = FixtureResearchReportSynthesizer(
        example.primary_fact_selection_fixture_path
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


def test_backend_has_exactly_thirty_method_path_operations() -> None:
    backend = create_app(settings=_offline_settings(), surface="legacy_workbench")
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
        ("POST", "/api/game-identities/matches/resolve"),
        ("POST", "/api/projects"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
        ("DELETE", "/api/projects/{project_id}"),
        ("GET", "/api/research-report-examples"),
        ("POST", "/api/research-report-examples/{example_id}/run"),
        ("POST", "/api/research-reports/igdb-game-profile"),
        ("POST", "/api/research-reports/wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile/user-page"),
        ("POST", "/api/research-reports/igdb-steam-store-player-feedback"),
        (
            "POST",
            "/api/research-reports/igdb-steam-store-player-feedback/user-page",
        ),
        ("GET", "/api/research-reports/history"),
        ("GET", "/api/research-reports/history/{report_id}"),
        ("DELETE", "/api/research-reports/history/{report_id}"),
        (
            "POST",
            "/api/research-reports/history/{report_id}/regeneration-intents",
        ),
        ("POST", "/api/research-reports/regeneration-intents/run"),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
        ),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
        ),
    }
