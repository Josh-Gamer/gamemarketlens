from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.models import (
    ClaimDraft,
    FactDraft,
    FactExtractionContent,
    ProviderStageMetadata,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchObject,
    SourceRecord,
    SourceReference,
    StructuredFact,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIReportSynthesisContent,
    OpenAIResearchReportSynthesizer,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportError,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile

_NOW = datetime(2026, 8, 2, 0, 0, tzinfo=UTC)
_PATH = "/api/research-reports/igdb-game-profile"
_REQUEST = {
    "igdb_id": 1942,
    "selected_title": "Synthetic Quest",
    "research_object_revision": 7,
}


class FakeSource:
    def __init__(self, title: str = "Synthetic Quest") -> None:
        self.title = title
        self.calls: list[int] = []
        self.cleanup_complete = False

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.calls.append(igdb_id)
        self.cleanup_complete = True
        return ProjectedIgdbGameProfile(
            source_game_id=igdb_id,
            title=self.title,
            canonical_url="https://www.igdb.com/games/synthetic-quest",
            retrieved_at=_NOW,
            content_text=json.dumps(
                {
                    "canonical_title": self.title,
                    "canonical_url": ("https://www.igdb.com/games/synthetic-quest"),
                    "developers": ["Synthetic Dev"],
                    "projection_limitations": [
                        "One exact-ID IGDB game-profile source only."
                    ],
                    "schema_version": "igdb_game_profile_source_v1",
                    "source_game_id": igdb_id,
                    "summary": "A bounded synthetic profile.",
                },
                separators=(",", ":"),
                sort_keys=True,
            ),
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
            prompt_version="openai-research-fact-extractor-v1",
            mode="online",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedSourceMaterial, ...],
    ) -> FactExtractionContent:
        del research_object
        self.calls += 1
        assert len(sources) == 1
        if self.source is not None:
            assert self.source.cleanup_complete
        return FactExtractionContent(
            facts=(
                FactDraft(
                    fact_type="game_profile",
                    subject="Synthetic Quest",
                    statement="IGDB identifies the selected game profile.",
                    classification="observation",
                    source_references=(
                        SourceReference(
                            source_id=sources[0].source_record.source_id,
                            locator="canonical_title",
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
            prompt_version="openai-research-report-synthesizer-v4",
            mode="online",
        )

    def synthesize(
        self,
        research_object: ResearchObject,
        source_records: tuple[SourceRecord, ...],
        facts: tuple[StructuredFact, ...],
        section_contract: Any,
    ) -> ReportSynthesisContent:
        del research_object, source_records
        self.calls += 1
        assert section_contract == GENERAL_REPORT_SECTION_CONTRACT
        sections: list[ReportSectionDraft] = []
        for index, definition in enumerate(GENERAL_REPORT_SECTION_CONTRACT):
            if index == 0:
                claim_count = max(1, self.primary_count + 1)
                claims = tuple(
                    ClaimDraft(
                        title=f"Selected IGDB profile {claim_index + 1}",
                        statement=(
                            "The report is bound to the explicitly selected IGDB "
                            f"game profile finding {claim_index + 1}."
                        ),
                        classification="observation",
                        fact_ids=(facts[0].fact_id,),
                        importance=(
                            "primary"
                            if claim_index < self.primary_count
                            else "supporting"
                        ),
                    )
                    for claim_index in range(claim_count)
                )
                sections.append(
                    ReportSectionDraft(
                        section_id=definition.section_id,
                        status="available",
                        summary="One-source selected-game profile summary.",
                        claims=claims,
                    )
                )
            else:
                sections.append(
                    ReportSectionDraft(
                        section_id=definition.section_id,
                        status="source_unavailable",
                        limitation=(
                            "The single IGDB source does not establish this section."
                        ),
                    )
                )
        return ReportSynthesisContent(sections=tuple(sections))


class ParsedSectionResponse:
    def __init__(self, output: object) -> None:
        self._output = output

    @property
    def output_parsed(self) -> object:
        return self._output


class ValidMixedSectionResponses:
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
    ) -> ParsedSectionResponse:
        del model, instructions
        self.calls.append({"text_format": text_format, "store": store})
        prefix = "<validated_research_facts>\n"
        suffix = "\n</validated_research_facts>"
        assert input.startswith(prefix) and input.endswith(suffix)
        safe_input = json.loads(input[len(prefix) : -len(suffix)])
        fact_id = safe_input["structured_facts"][0]["fact_id"]
        claim = {
            "claim_key": "draft-selected-profile",
            "title": "Synthetic selected profile",
            "statement": "The selected synthetic profile has bounded metadata.",
            "classification": "observation",
            "fact_ids": [fact_id],
        }
        unavailable_statuses = (
            "insufficient_evidence",
            "not_collected",
            "source_unavailable",
            "conflicting_sources",
        )
        sections = []
        for index, definition in enumerate(GENERAL_REPORT_SECTION_CONTRACT):
            if index == 0:
                sections.append(
                    {
                        "section_id": definition.section_id,
                        "status": "available",
                        "summary": "One-source selected-game profile summary.",
                        "limitation": None,
                        "claims": [claim],
                    }
                )
            else:
                sections.append(
                    {
                        "section_id": definition.section_id,
                        "status": unavailable_statuses[(index - 1) % 4],
                        "summary": None,
                        "limitation": (
                            "The single synthetic source cannot support this section."
                        ),
                        "claims": [],
                    }
                )
        parsed = text_format.model_validate(
            {
                "sections": sections,
                "primary_claim_keys": ["draft-selected-profile"],
            }
        )
        return ParsedSectionResponse(parsed)


class ValidMixedSectionOpenAIClient:
    def __init__(self) -> None:
        self._responses = ValidMixedSectionResponses()

    @property
    def responses(self) -> ValidMixedSectionResponses:
        return self._responses


class InvalidSectionResponses:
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
        del model, instructions, input
        self.calls.append({"text_format": text_format, "store": store})
        claim = {
            "claim_key": "draft-invalid-section-profile",
            "title": "Synthetic selected profile",
            "statement": "The selected synthetic profile has bounded metadata.",
            "classification": "observation",
            "fact_ids": ["fact-000000000000"],
        }
        sections = []
        for index, definition in enumerate(GENERAL_REPORT_SECTION_CONTRACT):
            if index == 0:
                sections.append(
                    {
                        "section_id": definition.section_id,
                        "status": "available",
                        "summary": None,
                        "limitation": None,
                        "claims": [claim],
                    }
                )
            else:
                sections.append(
                    {
                        "section_id": definition.section_id,
                        "status": "not_collected",
                        "summary": None,
                        "limitation": (
                            "This source scope did not collect that material."
                        ),
                        "claims": [],
                    }
                )
        text_format.model_validate(
            {
                "sections": sections,
                "primary_claim_keys": ["draft-invalid-section-profile"],
            }
        )
        raise AssertionError("invalid provider output unexpectedly passed")


class InvalidSectionOpenAIClient:
    def __init__(self) -> None:
        self._responses = InvalidSectionResponses()

    @property
    def responses(self) -> InvalidSectionResponses:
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
    ) -> ParsedSectionResponse:
        del model, instructions
        self.calls.append({"text_format": text_format, "store": store})
        prefix = "<validated_research_facts>\n"
        suffix = "\n</validated_research_facts>"
        assert input.startswith(prefix) and input.endswith(suffix)
        safe_input = json.loads(input[len(prefix) : -len(suffix)])
        fact_id = safe_input["structured_facts"][0]["fact_id"]
        claims = [
            {
                "claim_key": f"draft-selection-{index}",
                "title": f"Synthetic bounded selection {index}",
                "statement": f"Synthetic selection statement {index}.",
                "classification": "observation",
                "fact_ids": [fact_id],
            }
            for index in range(1, 7)
        ]
        claim_keys = [claim["claim_key"] for claim in claims]
        primary_claim_keys = [claim_keys[0]]
        if self.mutation == "selector_zero":
            primary_claim_keys = []
        elif self.mutation == "selector_six":
            primary_claim_keys = claim_keys
        elif self.mutation == "duplicate_claim_key":
            claims[1]["claim_key"] = claim_keys[0]
        elif self.mutation == "duplicate_primary_key":
            primary_claim_keys = [claim_keys[0], claim_keys[0]]
        else:
            primary_claim_keys = ["draft-missing-selection"]

        sections = [
            {
                "section_id": definition.section_id,
                "status": "available" if index == 0 else "not_collected",
                "summary": (
                    "Bounded synthetic selector summary." if index == 0 else None
                ),
                "limitation": (
                    None
                    if index == 0
                    else "The bounded source did not collect this section."
                ),
                "claims": claims if index == 0 else [],
            }
            for index, definition in enumerate(GENERAL_REPORT_SECTION_CONTRACT)
        ]
        parsed = text_format.model_validate(
            {
                "sections": sections,
                "primary_claim_keys": primary_claim_keys,
            }
        )
        return ParsedSectionResponse(parsed)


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
    }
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
        == "openai-research-report-synthesizer-v4"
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


def test_api_accepts_plain_union_mixed_provider_output_without_fallback() -> None:
    source = FakeSource()
    extractor = DynamicExtractor(source)
    openai_client = ValidMixedSectionOpenAIClient()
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
        == "openai-research-report-synthesizer-v4"
    )
    sections = data["json_export"]["sections"]
    assert len(sections) == 12
    assert sections[0]["status"] == "available"
    assert sections[0]["claim_ids"]
    assert {section["status"] for section in sections[1:]} == {
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    }
    assert all(section["claim_ids"] == [] for section in sections[1:])
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert openai_client.responses.calls == [
        {"text_format": OpenAIReportSynthesisContent, "store": False}
    ]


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

    assert response.status_code == 500
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "citation_validation",
            "message": (
                "A report must contain between 1 and 5 primary claims; "
                f"received {primary_count}."
            ),
            "field": None,
        }
    ]
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert synthesizer.calls == 1


def test_api_maps_invalid_openai_section_output_to_safe_provider_execution() -> None:
    source = FakeSource()
    extractor = DynamicExtractor(source)
    openai_client = InvalidSectionOpenAIClient()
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
    assert openai_client.responses.calls[0] == {
        "text_format": OpenAIReportSynthesisContent,
        "store": False,
    }


@pytest.mark.parametrize(
    "mutation",
    [
        "selector_zero",
        "selector_six",
        "duplicate_claim_key",
        "duplicate_primary_key",
        "unknown_primary_key",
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
    assert mutation not in response.text
    assert "draft-" not in response.text
    assert "Synthetic bounded selection" not in response.text
    assert "fact-" not in response.text
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert source.calls == [1942]
    assert source.cleanup_complete
    assert extractor.calls == 1
    assert openai_client.responses.calls == [
        {"text_format": OpenAIReportSynthesisContent, "store": False}
    ]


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
