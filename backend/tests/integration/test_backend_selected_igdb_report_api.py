from __future__ import annotations

import asyncio
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from selected_profile_openai_test_support import (
    SelectedProfileOpenAIClient,
    SelectedProfileOutputMode,
)

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
    FactDraft,
    ProviderStageMetadata,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIReportFactSelectionContent,
    OpenAIResearchReportSynthesizer,
    OpenAISelectedIgdbProfileFactExtractionContent,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_SUMMARY_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportError,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)

_NOW = datetime(2026, 8, 2, 0, 0, tzinfo=UTC)
_PATH = "/api/research-reports/igdb-game-profile"
_REQUEST = {
    "igdb_id": 1942,
    "selected_title": "Synthetic Quest",
    "research_object_revision": 7,
}


def _assert_bound_report_selection_format(text_format: object) -> None:
    assert isinstance(text_format, type)
    assert issubclass(text_format, OpenAIReportFactSelectionContent)
    assert text_format is not OpenAIReportFactSelectionContent


class FakeSource:
    def __init__(self, title: str = "Synthetic Quest") -> None:
        self.title = title
        self.calls: list[int] = []
        self.cleanup_complete = False

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.calls.append(igdb_id)
        self.cleanup_complete = True
        return project_igdb_game_profile(
            [
                {
                    "id": igdb_id,
                    "name": self.title,
                    "url": "https://www.igdb.com/games/synthetic-quest",
                    "summary": "A bounded synthetic profile.",
                    "storyline": "A bounded synthetic storyline.",
                    "genres": [{"name": "Adventure"}],
                    "game_modes": [{"name": "Single player"}],
                    "themes": [{"name": "Fantasy"}],
                    "player_perspectives": [{"name": "Third person"}],
                    "game_type": {"type": "Main Game"},
                    "game_status": {"status": "Released"},
                    "version_parent": None,
                    "version_title": None,
                    "parent_game": None,
                    "involved_companies": [
                        {
                            "developer": True,
                            "publisher": False,
                            "company": {"name": "Synthetic Dev"},
                        }
                    ],
                    "platforms": [{"name": "PC"}],
                    "first_release_date": 1_700_000_000,
                    "release_dates": [
                        {
                            "date": 1_700_000_000,
                            "human": "2023",
                            "platform": {"name": "PC"},
                            "release_region": {"region": "Worldwide"},
                            "status": {"name": "Full Release"},
                        }
                    ],
                }
            ],
            igdb_id,
            retrieved_at=_NOW,
        )


class BlockingSource(FakeSource):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.started.set()
        await self.release.wait()
        return await super().acquire(igdb_id)


class DynamicExtractor:
    def __init__(self, source: FakeSource | None = None) -> None:
        self.source = source
        self.calls = 0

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
        del research_object
        self.calls += 1
        assert len(sources) == 1
        if self.source is not None:
            assert self.source.cleanup_complete
        source_id = sources[0].material.source_record.source_id
        return FactExtractionResult(
            facts=(
                FactDraft(
                    fact_type="product_positioning",
                    subject="Synthetic Quest positioning",
                    statement=(
                        "The bounded summary positions Synthetic Quest as a "
                        "synthetic profile."
                    ),
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=source_id,
                            locator=IGDB_SUMMARY_LOCATOR,
                        ),
                    ),
                ),
                FactDraft(
                    fact_type="core_experience",
                    subject="Synthetic Quest core experience",
                    statement=(
                        "The bounded summary describes a synthetic profile experience."
                    ),
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=source_id,
                            locator=IGDB_SUMMARY_LOCATOR,
                        ),
                    ),
                ),
            )
        )


class DynamicSynthesizer:
    def __init__(self, primary_count: int = 1) -> None:
        if not 0 <= primary_count <= 6:
            raise ValueError("primary_count must be between 0 and 6")
        self.primary_count = primary_count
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
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan:
        del research_object
        self.calls += 1
        selected = tuple(
            candidate.fact_id for candidate in primary_candidates[: self.primary_count]
        )
        if self.primary_count in {0, 6}:
            return ReportFactSelectionPlan.model_construct(primary_fact_ids=selected)
        return ReportFactSelectionPlan(primary_fact_ids=selected)


class ParsedSelectionResponse:
    def __init__(self, output: object) -> None:
        self._output = output

    @property
    def output_parsed(self) -> object:
        return self._output


class ValidSelectionResponses:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> ParsedSelectionResponse:
        del model, instructions
        self.calls.append({"text_format": text_format, "store": store})
        prefix = "<primary_fact_selection_input>\n"
        suffix = "\n</primary_fact_selection_input>"
        assert input.startswith(prefix) and input.endswith(suffix)
        safe_input = json.loads(input[len(prefix) : -len(suffix)])
        assert set(safe_input) == {"research_object", "primary_candidates"}
        assert "source_records" not in input
        assert "coverage" not in input
        assert "section_contract" not in input
        fact_id = safe_input["primary_candidates"][0]["fact_id"]
        parsed = text_format.model_validate({"primary_fact_ids": (fact_id,)})
        return ParsedSelectionResponse(parsed)


class ValidSelectionOpenAIClient:
    def __init__(self) -> None:
        self._responses = ValidSelectionResponses()

    @property
    def responses(self) -> ValidSelectionResponses:
        return self._responses


class InvalidOutputResponses:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> Any:
        del model, instructions
        self.calls.append({"text_format": text_format, "store": store})
        prefix = "<primary_fact_selection_input>\n"
        suffix = "\n</primary_fact_selection_input>"
        safe_input = json.loads(input[len(prefix) : -len(suffix)])
        first = safe_input["primary_candidates"][0]["fact_id"]
        text_format.model_validate(
            {"primary_fact_ids": [first], "sections": ["forbidden"]}
        )
        raise AssertionError("invalid provider output unexpectedly passed")


class InvalidOutputOpenAIClient:
    def __init__(self) -> None:
        self._responses = InvalidOutputResponses()

    @property
    def responses(self) -> InvalidOutputResponses:
        return self._responses


class InvalidSelectionResponses:
    def __init__(self, mutation: str) -> None:
        self.mutation = mutation
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> ParsedSelectionResponse:
        del model, instructions
        self.calls.append({"text_format": text_format, "store": store})
        prefix = "<primary_fact_selection_input>\n"
        suffix = "\n</primary_fact_selection_input>"
        safe_input = json.loads(input[len(prefix) : -len(suffix)])
        fact_ids = [fact["fact_id"] for fact in safe_input["primary_candidates"][:6]]
        selected = [fact_ids[0]]
        if self.mutation == "selector_zero":
            selected = []
        elif self.mutation == "selector_six":
            selected = fact_ids
        elif self.mutation == "duplicate_primary_id":
            selected = [fact_ids[0], fact_ids[0]]
        elif self.mutation == "whitespace_primary_id":
            selected = [f" {fact_ids[0]}"]
        else:
            selected = ["fact-ffffffffffff"]
        parsed = text_format.model_validate({"primary_fact_ids": tuple(selected)})
        return ParsedSelectionResponse(parsed)


class InvalidSelectionOpenAIClient:
    def __init__(self, mutation: str) -> None:
        self._responses = InvalidSelectionResponses(mutation)

    @property
    def responses(self) -> InvalidSelectionResponses:
        return self._responses


def _settings(*, configured: bool = True) -> AppSettings:
    payload: dict[str, object] = {
        "GMI_RESEARCH_REPORT_PROVIDER": "openai" if configured else "mock",
        "GMI_IGDB_CLIENT_ID": "synthetic-client",
        "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
    }
    if configured:
        payload.update(
            {
                "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
                "OPENAI_API_KEY": "synthetic-key",
            }
        )
    return AppSettings.model_validate(payload)


def _service(
    source: FakeSource,
    *,
    primary_count: int = 1,
) -> tuple[SelectedIgdbResearchReportService, DynamicExtractor, DynamicSynthesizer]:
    extractor = DynamicExtractor(source)
    synthesizer = DynamicSynthesizer(primary_count)
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        provider_factory=lambda _settings: (extractor, synthesizer),
    )
    return service, extractor, synthesizer


def test_service_preflights_before_source_and_blocks_title_drift_before_llm() -> None:
    unconfigured_source = FakeSource()
    unconfigured = SelectedIgdbResearchReportService(
        unconfigured_source,
        _settings(configured=False),
        provider_factory=lambda _settings: (DynamicExtractor(), DynamicSynthesizer()),
    )
    try:
        asyncio.run(
            unconfigured.run(SelectedIgdbResearchReportRequest.model_validate(_REQUEST))
        )
    except ResearchReportPipelineError as error:
        assert error.kind == "provider_configuration"
    else:
        raise AssertionError("Missing report configuration must fail closed.")
    assert unconfigured_source.calls == []

    drifted_source = FakeSource(title="Different Game")
    drifted, extractor, synthesizer = _service(drifted_source)
    try:
        asyncio.run(
            drifted.run(SelectedIgdbResearchReportRequest.model_validate(_REQUEST))
        )
    except SelectedIgdbResearchReportError as error:
        assert error.status_code == 409
        assert error.category == "source_identity_mismatch"
        assert error.field == "selected_title"
    else:
        raise AssertionError("Title drift must fail closed.")
    assert drifted_source.calls == [1942]
    assert extractor.calls == 0
    assert synthesizer.calls == 0


def test_service_rejects_a_duplicate_for_the_entire_live_operation() -> None:
    async def scenario() -> None:
        source = BlockingSource()
        service, extractor, synthesizer = _service(source)
        request = SelectedIgdbResearchReportRequest.model_validate(_REQUEST)
        first = asyncio.create_task(service.run(request))
        await source.started.wait()
        with pytest.raises(SelectedIgdbResearchReportError) as busy:
            await service.run(request)
        assert busy.value.category == "identity_busy"
        assert busy.value.status_code == 409
        source.release.set()
        await first
        assert extractor.calls == 1
        assert synthesizer.calls == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("primary_count", [1, 5])
def test_api_returns_exact_selected_source_report_contract_and_no_store(
    primary_count: int,
) -> None:
    source = FakeSource()
    service, extractor, synthesizer = _service(
        source,
        primary_count=primary_count,
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert set(data) == {
        "operation",
        "research_source",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "history_capture",
    }
    assert data["history_capture"] == "not_configured"
    assert data["operation"] == "research_report_igdb_game_profile_run"
    assert data["research_source"] == {
        "provider": "igdb",
        "source_game_id": 1942,
        "title": "Synthetic Quest",
    }
    export = data["json_export"]
    assert export["research_object"]["canonical_source"] == "IGDB"
    assert export["research_object"]["canonical_source_id"] == "1942"
    assert export["research_object"]["revision"] == 7
    assert len(export["source_records"]) == 1
    record = export["source_records"][0]
    assert record["source_family"] == "identity_official_metadata"
    assert record["source_type"] == "igdb_game_profile"
    assert "third-party" in record["attribution"].lower()
    assert "not an official developer" in record["reuse_note"].lower()
    assert data["run_metadata"]["provider"] == "openai"
    assert data["run_metadata"]["provider_mode"] == "online"
    assert data["run_metadata"]["provider_call_count"] == 2
    assert (
        data["run_metadata"]["synthesizer_prompt_version"]
        == "openai-research-report-synthesizer-v6"
    )
    assert export["schema_version"] == "automatic_research_report_v1"
    assert export["report_contract_version"] == "general_game_report_v1"
    assert len(export["top_finding_claim_ids"]) == primary_count
    assert any(claim["importance"] == "supporting" for claim in export["report_claims"])
    assert data["rendered_markdown"] == export["markdown"]
    assert "one live, exact-ID IGDB game-profile source" in export["markdown"]
    assert len(response.content) < 1_048_576
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert synthesizer.calls == 1


def test_configured_history_saves_exact_successful_public_report(
    tmp_path: Path,
) -> None:
    service, _, _ = _service(FakeSource(), primary_count=1)
    history = AutomaticReportHistoryService(tmp_path / "history")
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_report_service=service,
            report_history_service=history,
        )
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["history_capture"] == "saved"
    assert payload["warnings"] == []
    report_id = payload["data"]["json_export"]["report_id"]
    detail = history.read(report_id)
    assert json.loads(detail.report_json) == payload["data"]["json_export"]
    assert detail.report_markdown == payload["data"]["rendered_markdown"]


def test_history_save_failure_preserves_success_and_returns_safe_warning(
    tmp_path: Path,
) -> None:
    service, _, _ = _service(FakeSource(), primary_count=1)
    invalid_root = tmp_path / "history-root-is-a-file"
    invalid_root.write_text("not a directory", encoding="utf-8")
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_report_service=service,
            report_history_service=AutomaticReportHistoryService(invalid_root),
        )
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["history_capture"] == "save_failed"
    assert payload["data"]["json_export"]["report_id"].startswith("report-")
    assert payload["warnings"] == [
        {
            "category": "report_history_capture",
            "message": (
                "The report was generated successfully, but it could not be saved "
                "to automatic-report history."
            ),
        }
    ]
    assert str(tmp_path) not in json.dumps(payload)


def test_api_accepts_flat_primary_selection_output_without_fallback() -> None:
    source = FakeSource()
    extractor = DynamicExtractor(source)
    openai_client = ValidSelectionOpenAIClient()
    synthesizer = OpenAIResearchReportSynthesizer(openai_client, "bounded-model")
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        provider_factory=lambda _settings: (extractor, synthesizer),
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert data["run_metadata"]["provider"] == "openai"
    assert data["run_metadata"]["provider_mode"] == "online"
    assert data["run_metadata"]["provider_call_count"] == 2
    assert (
        data["run_metadata"]["synthesizer_prompt_version"]
        == "openai-research-report-synthesizer-v6"
    )
    sections = data["json_export"]["sections"]
    assert len(sections) == 12
    assert sections[0]["status"] == "available"
    assert sections[0]["claim_ids"]
    assert sections[1]["status"] == "available"
    assert sections[1]["claim_ids"]
    by_id = {section["section_id"]: section for section in sections}
    for section_id in (
        "product_positioning",
        "core_experience_and_differentiation",
        "evidence_and_limitations",
    ):
        assert by_id[section_id]["status"] == "available"
        assert by_id[section_id]["claim_ids"]
    unavailable = tuple(
        section
        for section in sections
        if section["section_id"]
        not in {
            "executive_summary",
            "game_profile",
            "product_positioning",
            "core_experience_and_differentiation",
            "evidence_and_limitations",
        }
    )
    assert {section["status"] for section in unavailable} == {
        "insufficient_evidence",
        "not_collected",
    }
    assert all(section["claim_ids"] == [] for section in unavailable)
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert len(openai_client.responses.calls) == 1
    assert openai_client.responses.calls[0]["store"] is False
    _assert_bound_report_selection_format(
        openai_client.responses.calls[0]["text_format"]
    )


def test_default_selected_provider_accepts_source_local_summary_and_storyline() -> None:
    source = FakeSource()
    openai_client = SelectedProfileOpenAIClient("g4_source_local")
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["run_metadata"]["provider_call_count"] == 2
    assert data["run_metadata"]["extractor_prompt_version"] == (
        "openai-research-selected-profile-fact-extractor-v2"
    )
    extracted = [
        fact
        for fact in data["json_export"]["structured_facts"]
        if fact["subject"].startswith("Synthetic profile")
    ]
    assert len(extracted) == 2
    assert all(len(fact["source_references"]) == 1 for fact in extracted)
    assert [call["stage"] for call in openai_client.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert openai_client.responses.calls[0]["text_format"] is (
        OpenAISelectedIgdbProfileFactExtractionContent
    )
    _assert_bound_report_selection_format(
        openai_client.responses.calls[1]["text_format"]
    )
    assert all(call["store"] is False for call in openai_client.responses.calls)
    assert source.calls == [1942]
    assert source.cleanup_complete


def test_selected_provider_rejects_summary_storyline_merge_before_selector() -> None:
    source = FakeSource()
    openai_client = SelectedProfileOpenAIClient("g4_multi_reference")
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "provider_execution",
                "message": (
                    "The fact-extraction output did not satisfy the required "
                    "structured contract."
                ),
                "field": None,
            }
        ],
    }
    assert re.search(r"fact-[0-9a-f]{12}", response.text) is None
    assert "claim-" not in response.text
    assert "rendered_markdown" not in response.text
    assert "Merged synthetic profile" not in response.text
    assert [call["stage"] for call in openai_client.responses.calls] == ["extraction"]
    assert openai_client.responses.calls[0]["store"] is False
    assert source.calls == [1942]
    assert source.cleanup_complete


@pytest.mark.parametrize(
    "mode",
    ["g4_summary_positioning_overflow", "g4_summary_core_overflow"],
)
def test_selected_provider_rejects_same_type_summary_overflow_before_selector(
    mode: SelectedProfileOutputMode,
) -> None:
    source = FakeSource()
    openai_client = SelectedProfileOpenAIClient(mode)
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.json()["errors"] == [
        {
            "category": "provider_execution",
            "message": (
                "The fact-extraction output did not satisfy the required "
                "structured contract."
            ),
            "field": None,
        }
    ]
    assert [call["stage"] for call in openai_client.responses.calls] == ["extraction"]
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert source.calls == [1942]
    assert source.cleanup_complete


@pytest.mark.parametrize("primary_count", [0, 6])
def test_selected_report_primary_count_failures_publish_no_success_data(
    primary_count: int,
) -> None:
    source = FakeSource()
    service, extractor, synthesizer = _service(
        source,
        primary_count=primary_count,
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "provider_execution",
            "message": (
                "The report-synthesis plan did not satisfy the required "
                "structured contract."
            ),
            "field": None,
        }
    ]
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert synthesizer.calls == 1


def test_api_maps_forbidden_openai_output_field_to_safe_provider_execution() -> None:
    source = FakeSource()
    extractor = DynamicExtractor(source)
    openai_client = InvalidOutputOpenAIClient()
    synthesizer = OpenAIResearchReportSynthesizer(openai_client, "bounded-model")
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        provider_factory=lambda _settings: (extractor, synthesizer),
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "provider_execution",
                "message": (
                    "The OpenAI report-synthesis output did not satisfy the required "
                    "structured contract."
                ),
                "field": None,
            }
        ],
    }
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert "claim-" not in response.text
    assert "fact-" not in response.text
    assert "Synthetic selected profile" not in response.text
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert len(openai_client.responses.calls) == 1
    assert openai_client.responses.calls[0]["store"] is False
    _assert_bound_report_selection_format(
        openai_client.responses.calls[0]["text_format"]
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "selector_zero",
        "selector_six",
        "duplicate_primary_id",
        "whitespace_primary_id",
        "unknown_primary_id",
    ],
)
def test_api_maps_invalid_openai_primary_selection_to_safe_provider_execution(
    mutation: str,
) -> None:
    source = FakeSource()
    extractor = DynamicExtractor(source)
    openai_client = InvalidSelectionOpenAIClient(mutation)
    synthesizer = OpenAIResearchReportSynthesizer(openai_client, "bounded-model")
    service = SelectedIgdbResearchReportService(
        source,
        _settings(),
        provider_factory=lambda _settings: (extractor, synthesizer),
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    expected_message = (
        "The OpenAI report-synthesis output did not satisfy the required structured "
        "contract."
        if mutation
        in {
            "selector_zero",
            "selector_six",
            "whitespace_primary_id",
            "unknown_primary_id",
        }
        else (
            "The report-synthesis plan did not satisfy the required structured "
            "contract."
        )
    )
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "provider_execution",
                "message": expected_message,
                "field": None,
            }
        ],
    }
    assert mutation not in response.text
    assert "draft-" not in response.text
    assert "Synthetic bounded selection" not in response.text
    assert "fact-" not in response.text
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert len(openai_client.responses.calls) == 1
    assert openai_client.responses.calls[0]["store"] is False
    _assert_bound_report_selection_format(
        openai_client.responses.calls[0]["text_format"]
    )


def test_api_rejects_query_extra_and_invalid_fields_before_service_call() -> None:
    source = FakeSource()
    service, extractor, synthesizer = _service(source)
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    )

    responses = [
        client.post(f"{_PATH}?unexpected=1", json=_REQUEST),
        client.post(_PATH, json={**_REQUEST, "unexpected": True}),
        client.post(_PATH, json={**_REQUEST, "igdb_id": 0}),
        client.post(_PATH, json={**_REQUEST, "research_object_revision": "7"}),
    ]
    assert [response.status_code for response in responses] == [400, 400, 400, 400]
    assert all(
        response.json()["errors"][0]["category"] == "research_report_input"
        for response in responses
    )
    assert all(
        response.headers["cache-control"] == "no-store" for response in responses
    )
    assert source.calls == []
    assert extractor.calls == 0
    assert synthesizer.calls == 0


def test_health_advertises_selected_igdb_report_capability() -> None:
    source = FakeSource()
    service, _, _ = _service(source)
    response = TestClient(
        create_app(settings=_settings(), selected_igdb_report_service=service)
    ).get("/api/health")

    assert response.status_code == 200
    assert (
        "research_report_igdb_game_profile_run"
        in response.json()["data"]["capabilities"]
    )
