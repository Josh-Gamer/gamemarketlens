from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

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

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.calls.append(igdb_id)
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
        del research_object
        self.calls += 1
        assert len(sources) == 1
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
    def __init__(self) -> None:
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-report-synthesizer-v1",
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
                sections.append(
                    ReportSectionDraft(
                        section_id=definition.section_id,
                        status="available",
                        summary="One-source selected-game profile summary.",
                        claims=(
                            ClaimDraft(
                                title="Selected IGDB profile",
                                statement=(
                                    "The report is bound to the explicitly selected "
                                    "IGDB game profile."
                                ),
                                classification="observation",
                                fact_ids=(facts[0].fact_id,),
                                importance="primary",
                            ),
                        ),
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
) -> tuple[SelectedIgdbResearchReportService, DynamicExtractor, DynamicSynthesizer]:
    extractor = DynamicExtractor()
    synthesizer = DynamicSynthesizer()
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


def test_api_returns_exact_selected_source_report_contract_and_no_store() -> None:
    source = FakeSource()
    service, extractor, synthesizer = _service(source)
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
    assert data["rendered_markdown"] == export["markdown"]
    assert "one live, exact-ID IGDB game-profile source" in export["markdown"]
    assert source.calls == [1942]
    assert extractor.calls == 1
    assert synthesizer.calls == 1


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
