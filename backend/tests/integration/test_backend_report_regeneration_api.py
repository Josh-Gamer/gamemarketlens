"""Offline FastAPI integration tests for single-use same-scope regeneration."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from runpy import run_path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.api.app import create_app
from game_market_intel.api.report_history import (
    AutomaticReportHistoryCaptureOutcome,
)
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    selected_igdb_profile_budget,
)
from game_market_intel.research_reports.models import (
    ProviderStageMetadata,
    ResearchObject,
    ResearchReportResult,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    EligibleAutomaticReportOperation,
    IgdbGameProfileOperationMetadata,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    IgdbGameProfileRegenerationDescriptor,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.services.report_regeneration_requests import (
    request_from_regeneration_descriptor,
)
from game_market_intel.services.research_reports import (
    run_research_report_from_validated_materials,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportResult,
    SelectedIgdbResearchReportService,
    SelectedIgdbResearchSource,
    build_igdb_validated_material,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
    SteamBrowserSubmission,
)
from game_market_intel.sources.igdb_game_profile import project_igdb_game_profile
from game_market_intel.storage.errors import (
    AutomaticReportHistoryRegenerationUnavailableError,
)

_REPORT_HISTORY_TEST_SUPPORT = run_path(
    str(Path(__file__).parents[1] / "unit" / "report_history_test_support.py")
)
make_descriptor = cast(Any, _REPORT_HISTORY_TEST_SUPPORT["make_descriptor"])
make_request = cast(Any, _REPORT_HISTORY_TEST_SUPPORT["make_request"])
write_exact_v1_bundle = cast(
    Any,
    _REPORT_HISTORY_TEST_SUPPORT["write_exact_v1_bundle"],
)

api_app = import_module("game_market_intel.api.app")

_HISTORY_PATH = "/api/research-reports/history"
_RUN_PATH = "/api/research-reports/regeneration-intents/run"
_BROWSER_PATH = (
    "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"
)
_FEEDBACK_BROWSER_PATH = (
    "/api/research-reports/regeneration-intents/"
    "igdb-steam-store-player-feedback/user-page"
)
_PARENT_REPORT_ID = "report-a11111111111"
_CHILD_REPORT_ID = "report-b22222222222"


def _settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )


class EmptyOpenAiExtractor:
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
        return FactExtractionResult()


class FirstFactOpenAiSynthesizer:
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
        return ReportFactSelectionPlan(
            primary_fact_ids=(primary_candidates[0].fact_id,)
        )


def _report_result(report_id: str, hour: int) -> ResearchReportResult:
    timestamp = datetime(2026, 8, 25, hour, tzinfo=UTC)
    profile = project_igdb_game_profile(
        [
            {
                "id": 123,
                "name": "Example",
                "url": "https://www.igdb.com/games/example",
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
        123,
        retrieved_at=timestamp,
    )
    research_object, material = build_igdb_validated_material(profile, revision=1)
    return run_research_report_from_validated_materials(
        research_object,
        (material,),
        EmptyOpenAiExtractor(),
        FirstFactOpenAiSynthesizer(),
        budget_plan=selected_igdb_profile_budget(),
        clock=lambda: timestamp,
        report_id_factory=lambda: report_id,
    )


def _parent_request() -> AutomaticReportHistorySaveRequest:
    result = _report_result(_PARENT_REPORT_ID, 1)
    report = result.report.model_copy(
        update={
            "source_records": tuple(
                source.model_copy(update={"provider_source_id": "123"})
                if index == 0
                else source
                for index, source in enumerate(result.report.source_records)
            )
        }
    )
    provider = report.provider_metadata
    return AutomaticReportHistorySaveRequest(
        operation="research_report_igdb_game_profile_run",
        rendered_markdown=report.markdown,
        json_export=report,
        run_metadata=AutomaticReportRunMetadata(
            schema_version=report.schema_version,
            report_contract_version=report.report_contract_version,
            report_id=report.report_id,
            generated_at=report.generated_at,
            provider=provider.provider,
            provider_mode=provider.mode,
            extractor_model=provider.extractor_model,
            extractor_prompt_version=provider.extractor_prompt_version,
            synthesizer_model=provider.synthesizer_model,
            synthesizer_prompt_version=provider.synthesizer_prompt_version,
            provider_call_count=provider.provider_call_count,
        ),
        operation_metadata=IgdbGameProfileOperationMetadata(igdb_source_id="123"),
        regeneration_descriptor=IgdbGameProfileRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            research_object_revision=1,
        ),
        lineage=AutomaticReportHistoryLineageRequest(
            refinement_kind="initial",
            parent_report_id=None,
            refinement_note=None,
        ),
    )


class RecordingSelectedIgdbService:
    def __init__(self) -> None:
        self.calls: list[SelectedIgdbResearchReportRequest] = []

    async def run(
        self, request: SelectedIgdbResearchReportRequest
    ) -> SelectedIgdbResearchReportResult:
        self.calls.append(request)
        return SelectedIgdbResearchReportResult(
            research_source=SelectedIgdbResearchSource(
                source_game_id=request.igdb_id,
                title=request.selected_title,
            ),
            report_result=_report_result(_CHILD_REPORT_ID, 2),
        )


class ParentDeletingSelectedIgdbService(RecordingSelectedIgdbService):
    def __init__(self, history: AutomaticReportHistoryService) -> None:
        super().__init__()
        self.history = history

    async def run(
        self, request: SelectedIgdbResearchReportRequest
    ) -> SelectedIgdbResearchReportResult:
        result = await super().run(request)
        self.history.delete(_PARENT_REPORT_ID)
        return result


class StubReportResult:
    warnings: tuple[str, ...] = ()


class RecordingAnyReportService:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
        self.run_guard = threading.Lock()

    def preflight_providers(self) -> tuple[Any, Any]:
        raise AssertionError("preflight must not run before the regeneration request")

    async def run(self, *args: object, **kwargs: object) -> StubReportResult:
        self.calls.append((args, kwargs))
        return StubReportResult()


class RecordingBrowserReportService:
    def __init__(self, coordinator: SteamBrowserHandoffCoordinator) -> None:
        self.coordinator = coordinator
        self.calls: list[SteamBrowserSubmission] = []

    async def run(
        self,
        submission: SteamBrowserSubmission,
        page_html: str,
        **kwargs: object,
    ) -> StubReportResult:
        del page_html, kwargs
        self.coordinator.consume_submission(submission)
        self.calls.append(submission)
        return StubReportResult()


class CaptureRecorder:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        data: dict[str, Any],
        **kwargs: Any,
    ) -> AutomaticReportHistoryCaptureOutcome:
        self.calls.append(kwargs)
        return AutomaticReportHistoryCaptureOutcome(
            data={**data, "history_capture": "saved"},
            warning=None,
            worst_case_response_bytes=1,
        )


def _projection(
    operation: EligibleAutomaticReportOperation,
) -> Callable[[object, object], dict[str, Any]]:
    def project(_request: object, _result: object) -> dict[str, Any]:
        return {"operation": operation}

    return project


def _install_projection_stubs(monkeypatch: MonkeyPatch) -> CaptureRecorder:
    operations: dict[str, EligibleAutomaticReportOperation] = {
        "selected_igdb_research_report_run_data": (
            "research_report_igdb_game_profile_run"
        ),
        "selected_wikidata_research_report_run_data": (
            "research_report_wikidata_game_profile_run"
        ),
        "selected_igdb_wikidata_research_report_run_data": (
            "research_report_igdb_wikidata_game_profile_run"
        ),
        "selected_igdb_steam_research_report_run_data": (
            "research_report_igdb_steam_store_profile_run"
        ),
        "selected_igdb_steam_player_feedback_run_data": (
            "research_report_igdb_steam_store_player_feedback_run"
        ),
        "steam_browser_report_run_data": (
            "research_report_igdb_steam_store_browser_page_run"
        ),
        "player_feedback_browser_report_run_data": (
            "research_report_igdb_steam_store_player_feedback_browser_page_run"
        ),
    }
    for name, operation in operations.items():
        monkeypatch.setattr(api_app, name, _projection(operation))

    def no_warnings(_result: object) -> tuple[tuple[str, str], ...]:
        return ()

    monkeypatch.setattr(
        api_app, "player_feedback_current_response_warnings", no_warnings
    )
    capture = CaptureRecorder()
    monkeypatch.setattr(api_app, "capture_successful_automatic_report", capture)
    return capture


def _client(
    tmp_path: Path,
) -> tuple[TestClient, AutomaticReportHistoryService, RecordingSelectedIgdbService]:
    history = AutomaticReportHistoryService(tmp_path / "history")
    history.save(_parent_request())
    report_service = RecordingSelectedIgdbService()
    client = TestClient(
        create_app(
            settings=_settings(),
            report_history_service=history,
            selected_igdb_report_service=cast(
                SelectedIgdbResearchReportService, report_service
            ),
        )
    )
    return client, history, report_service


def _create_intent(client: TestClient) -> str:
    response = client.post(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()["data"]
    assert set(data) == {
        "operation",
        "regeneration_intent_id",
        "parent_report_id",
        "generation_operation",
        "report_family",
        "execution_kind",
        "expires_at",
        "research_object",
    }
    assert data["operation"] == "research_report_regeneration_intent_create"
    assert data["execution_kind"] == "direct"
    assert len(data["regeneration_intent_id"]) == 43
    serialized = json.dumps(data)
    for private_name in (
        "descriptor_version",
        "scope_sha256",
        "igdb_id",
        "research_object_revision",
    ):
        assert private_name not in serialized
    return cast(str, data["regeneration_intent_id"])


def test_history_read_adds_only_derived_regeneration_eligibility_and_health_is_30(
    tmp_path: Path,
) -> None:
    client, _history, _report_service = _client(tmp_path)

    detail = client.get(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}").json()["data"]
    assert detail["regeneration_eligibility"] == {
        "status": "available",
        "execution_kind": "direct",
    }
    assert "regeneration_descriptor" not in json.dumps(detail)
    health = client.get("/api/health").json()["data"]
    assert len(health["capabilities"]) == 30
    assert health["capabilities"][-4:] == [
        "research_report_regeneration_intent_create",
        "research_report_regeneration_direct_run",
        "research_report_regeneration_steam_store_browser_rehandoff",
        "research_report_regeneration_player_feedback_browser_rehandoff",
    ]
    routes = {
        (route.path, method)
        for route in cast(FastAPI, client.app).routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
        for method in (route.methods or set())
        if method in {"GET", "POST", "DELETE"}
    }
    assert len(routes) == 30


def test_v1_browser_v2_and_cleanup_pending_eligibility_are_proactive(
    tmp_path: Path,
) -> None:
    v1_root = tmp_path / "v1"
    write_exact_v1_bundle(v1_root, make_request(_PARENT_REPORT_ID))
    v1_service = AutomaticReportHistoryService(v1_root)
    v1_client = TestClient(
        create_app(settings=_settings(), report_history_service=v1_service)
    )
    v1 = v1_client.get(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}")
    assert v1.status_code == 200
    assert v1.json()["data"]["regeneration_eligibility"] == {
        "status": "legacy_unavailable",
        "execution_kind": None,
    }
    with pytest.raises(AutomaticReportHistoryRegenerationUnavailableError):
        v1_service.read_regeneration_context(_PARENT_REPORT_ID)

    browser_service = AutomaticReportHistoryService(tmp_path / "browser")
    browser_service.save(
        make_request(
            _PARENT_REPORT_ID,
            operation="research_report_igdb_steam_store_browser_page_run",
        )
    )
    browser = TestClient(
        create_app(settings=_settings(), report_history_service=browser_service)
    ).get(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}")
    assert browser.status_code == 200
    assert browser.json()["data"]["regeneration_eligibility"] == {
        "status": "available",
        "execution_kind": "browser_assisted",
    }

    cleanup_base = AutomaticReportHistoryService(tmp_path / "cleanup")
    cleanup_base.save(make_request(_PARENT_REPORT_ID))

    class CleanupPendingHistoryService:
        def read(self, report_id: str) -> object:
            return cleanup_base.read(report_id).model_copy(
                update={"cleanup_pending": True}
            )

        def read_regeneration_context(self, _report_id: str) -> object:
            raise AutomaticReportHistoryRegenerationUnavailableError(
                "Synthetic cleanup pending"
            )

    cleanup_client = TestClient(
        create_app(
            settings=_settings(),
            report_history_service=cast(Any, CleanupPendingHistoryService()),
        )
    )
    cleanup = cleanup_client.get(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}")
    assert cleanup.status_code == 200
    assert cleanup.json()["data"]["regeneration_eligibility"] == {
        "status": "cleanup_pending",
        "execution_kind": None,
    }
    unavailable = cleanup_client.post(
        f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents"
    )
    assert unavailable.status_code == 409
    assert unavailable.json()["errors"][0]["category"] == (
        "research_report_regeneration_unavailable"
    )


def test_direct_regeneration_is_single_use_and_saves_explicit_child_lineage(
    tmp_path: Path,
) -> None:
    client, history, report_service = _client(tmp_path)
    intent_id = _create_intent(client)

    response = client.post(
        _RUN_PATH,
        content=json.dumps({"regeneration_intent_id": intent_id}),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["operation"] == "research_report_igdb_game_profile_run"
    assert payload["data"]["history_capture"] == "saved"
    assert len(report_service.calls) == 1
    assert report_service.calls[0] == SelectedIgdbResearchReportRequest(
        igdb_id=123,
        selected_title="Example",
        research_object_revision=1,
    )
    children = [
        report
        for report in history.list().reports
        if report.parent_report_id == _PARENT_REPORT_ID
    ]
    assert len(children) == 1
    assert children[0].report_id != _PARENT_REPORT_ID
    assert children[0].generation_number == 1
    assert children[0].root_report_id == _PARENT_REPORT_ID
    parent_context = history.read_regeneration_context(_PARENT_REPORT_ID)
    child_context = history.read_regeneration_context(children[0].report_id)
    assert (
        child_context.regeneration_descriptor == parent_context.regeneration_descriptor
    )
    assert child_context.scope_sha256 == parent_context.scope_sha256

    replay = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_replayed"
    )
    assert intent_id not in json.dumps(replay.json())
    assert len(report_service.calls) == 1


_DIRECT_CASES: tuple[tuple[EligibleAutomaticReportOperation, str], ...] = (
    ("research_report_igdb_game_profile_run", "igdb"),
    ("research_report_wikidata_game_profile_run", "wikidata"),
    ("research_report_igdb_wikidata_game_profile_run", "combined"),
    ("research_report_igdb_steam_store_profile_run", "steam"),
    ("research_report_igdb_steam_store_player_feedback_run", "feedback"),
)


@pytest.mark.parametrize("operation,owner", _DIRECT_CASES)
def test_all_five_direct_families_dispatch_only_after_exact_reconstruction(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    operation: EligibleAutomaticReportOperation,
    owner: str,
) -> None:
    history = AutomaticReportHistoryService(tmp_path / operation)
    history.save(make_request(_PARENT_REPORT_ID, operation=operation))
    services = {
        name: RecordingAnyReportService()
        for name in ("igdb", "wikidata", "combined", "steam", "feedback")
    }
    capture = _install_projection_stubs(monkeypatch)
    client = TestClient(
        create_app(
            settings=_settings(),
            report_history_service=history,
            selected_igdb_report_service=cast(Any, services["igdb"]),
            selected_wikidata_report_service=cast(Any, services["wikidata"]),
            selected_igdb_wikidata_report_service=cast(Any, services["combined"]),
            selected_igdb_steam_regeneration_report_service=cast(
                Any, services["steam"]
            ),
            selected_igdb_steam_player_feedback_regeneration_report_service=cast(
                Any, services["feedback"]
            ),
        )
    )

    intent_id = _create_intent(client)
    assert all(service.calls == [] for service in services.values())
    response = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["data"]["operation"] == operation
    assert response.json()["data"]["history_capture"] == "saved"
    assert len(services[owner].calls) == 1
    assert all(
        service.calls == [] for name, service in services.items() if name != owner
    )
    submitted = services[owner].calls[0][0][0]
    descriptor = make_descriptor(operation)
    assert submitted == request_from_regeneration_descriptor(descriptor)
    assert len(capture.calls) == 1
    lineage = cast(AutomaticReportHistoryLineageRequest, capture.calls[0]["lineage"])
    assert lineage == AutomaticReportHistoryLineageRequest(
        refinement_kind="rerun_same_scope",
        parent_report_id=_PARENT_REPORT_ID,
        refinement_note=None,
    )


_BROWSER_CASES: tuple[
    tuple[EligibleAutomaticReportOperation, str, str, str, str], ...
] = (
    (
        "research_report_igdb_steam_store_browser_page_run",
        _BROWSER_PATH,
        _FEEDBACK_BROWSER_PATH,
        "profile",
        "research_report_regeneration_igdb_steam_store_browser_page_pairing",
    ),
    (
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
        _FEEDBACK_BROWSER_PATH,
        _BROWSER_PATH,
        "feedback",
        (
            "research_report_regeneration_igdb_steam_store_player_feedback_"
            "browser_page_pairing"
        ),
    ),
)


@pytest.mark.parametrize(
    "operation,path,cross_path,owner,pairing_operation", _BROWSER_CASES
)
def test_both_browser_families_use_fresh_capability_isolated_single_use_pairings(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    operation: EligibleAutomaticReportOperation,
    path: str,
    cross_path: str,
    owner: str,
    pairing_operation: str,
) -> None:
    history = AutomaticReportHistoryService(tmp_path / owner)
    history.save(make_request(_PARENT_REPORT_ID, operation=operation))
    profile_coordinator = SteamBrowserHandoffCoordinator()
    feedback_coordinator = SteamBrowserHandoffCoordinator()
    services = {
        "profile": RecordingBrowserReportService(profile_coordinator),
        "feedback": RecordingBrowserReportService(feedback_coordinator),
    }
    capture = _install_projection_stubs(monkeypatch)
    client = TestClient(
        create_app(
            settings=_settings(),
            report_history_service=history,
            regeneration_steam_browser_handoff_coordinator=profile_coordinator,
            regeneration_player_feedback_handoff_coordinator=feedback_coordinator,
            selected_igdb_steam_regeneration_browser_report_service=cast(
                Any, services["profile"]
            ),
            selected_igdb_steam_player_feedback_regeneration_browser_report_service=cast(
                Any, services["feedback"]
            ),
        )
    )

    intent_response = client.post(
        f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents"
    )
    assert intent_response.status_code == 200
    intent_data = intent_response.json()["data"]
    assert intent_data["execution_kind"] == "browser_assisted"
    assert all(service.calls == [] for service in services.values())
    begin_request = {
        "handoff_stage": "begin",
        "regeneration_intent_id": intent_data["regeneration_intent_id"],
    }
    wrong_order = client.post(
        path,
        content=json.dumps(
            {
                "regeneration_intent_id": intent_data["regeneration_intent_id"],
                "handoff_stage": "begin",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    query = client.post(f"{path}?extra=1", json=begin_request)
    assert wrong_order.status_code == 400
    assert query.status_code == 400
    assert all(service.calls == [] for service in services.values())

    begin = client.post(path, json=begin_request)
    assert begin.status_code == 200
    assert begin.headers["cache-control"] == "no-store"
    pairing = begin.json()["data"]
    assert pairing["operation"] == pairing_operation
    assert all(service.calls == [] for service in services.values())

    intent_replay = client.post(path, json=begin_request)
    assert intent_replay.status_code == 409
    assert intent_replay.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_replayed"
    )
    research_object = cast(dict[str, Any], pairing["research_object"])
    submit_request = {
        "handoff_stage": "submit",
        "igdb_id": research_object["igdb_id"],
        "selected_title": research_object["selected_title"],
        "steam_app_id": research_object["steam_app_id"],
        "steam_expected_title": research_object["steam_expected_title"],
        "research_object_revision": research_object["research_object_revision"],
        "pairing_id": pairing["pairing_id"],
        "pairing_token": pairing["pairing_token"],
        "bridge_nonce": pairing["bridge_nonce"],
        "capture_method": "webextension_active_tab",
        "capture_protocol": pairing["capture_protocol"],
        "page_url": (
            f"https://store.steampowered.com/app/{research_object['steam_app_id']}/"
        ),
        "page_html": '<html lang="en"><title>Example</title></html>',
    }
    cross = client.post(cross_path, json=submit_request)
    assert cross.status_code == 409
    assert cross.json()["errors"][0]["category"] == (
        "source_browser_handoff_not_eligible"
    )
    assert all(service.calls == [] for service in services.values())

    submitted = client.post(path, json=submit_request)
    assert submitted.status_code == 200
    assert submitted.headers["cache-control"] == "no-store"
    assert len(services[owner].calls) == 1
    assert all(
        service.calls == [] for name, service in services.items() if name != owner
    )
    assert len(capture.calls) == 1
    lineage = cast(AutomaticReportHistoryLineageRequest, capture.calls[0]["lineage"])
    assert lineage.parent_report_id == _PARENT_REPORT_ID
    assert lineage.refinement_kind == "rerun_same_scope"

    pairing_replay = client.post(path, json=submit_request)
    assert pairing_replay.status_code == 409
    assert pairing_replay.json()["errors"][0]["category"] == (
        "source_browser_handoff_replayed"
    )
    assert len(services[owner].calls) == 1

    next_intent = client.post(
        f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents"
    ).json()["data"]
    next_begin = client.post(
        path,
        json={
            "handoff_stage": "begin",
            "regeneration_intent_id": next_intent["regeneration_intent_id"],
        },
    )
    assert next_begin.status_code == 200
    next_pairing = next_begin.json()["data"]
    assert next_pairing["pairing_id"] != pairing["pairing_id"]
    assert next_pairing["pairing_token"] != pairing["pairing_token"]
    assert next_pairing["bridge_nonce"] != pairing["bridge_nonce"]
    next_research_object = cast(dict[str, Any], next_pairing["research_object"])
    cancel_request = {
        "handoff_stage": "cancel",
        "igdb_id": next_research_object["igdb_id"],
        "selected_title": next_research_object["selected_title"],
        "steam_app_id": next_research_object["steam_app_id"],
        "steam_expected_title": next_research_object["steam_expected_title"],
        "research_object_revision": next_research_object["research_object_revision"],
        "pairing_id": next_pairing["pairing_id"],
        "pairing_token": next_pairing["pairing_token"],
        "bridge_nonce": next_pairing["bridge_nonce"],
        "cancel_reason": "user_cancelled",
    }
    cancelled = client.post(path, json=cancel_request)
    assert cancelled.status_code == 200
    assert cancelled.json()["data"]["operation"] == f"{pairing_operation}_cancel"
    cancel_replay = client.post(path, json=cancel_request)
    assert cancel_replay.status_code == 409
    assert cancel_replay.json()["errors"][0]["category"] == (
        "source_browser_handoff_replayed"
    )


def test_cross_capability_rejection_does_not_consume_direct_intent(
    tmp_path: Path,
) -> None:
    client, _history, report_service = _client(tmp_path)
    intent_id = _create_intent(client)

    cross = client.post(
        _BROWSER_PATH,
        json={"handoff_stage": "begin", "regeneration_intent_id": intent_id},
    )
    assert cross.status_code == 409
    assert cross.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_stale"
    )
    assert intent_id not in json.dumps(cross.json())
    assert report_service.calls == []

    valid = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})
    assert valid.status_code == 200
    assert len(report_service.calls) == 1


def test_parent_loss_after_intent_consumption_fails_before_source_call(
    tmp_path: Path,
) -> None:
    client, _history, report_service = _client(tmp_path)
    intent_id = _create_intent(client)
    deleted = client.delete(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}")
    assert deleted.status_code == 200

    response = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})
    assert response.status_code == 409
    assert response.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_stale"
    )
    assert report_service.calls == []
    replay = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})
    assert replay.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_replayed"
    )


def test_parent_loss_after_generation_returns_current_result_but_saves_no_child(
    tmp_path: Path,
) -> None:
    history = AutomaticReportHistoryService(tmp_path / "history")
    history.save(_parent_request())
    report_service = ParentDeletingSelectedIgdbService(history)
    client = TestClient(
        create_app(
            settings=_settings(),
            report_history_service=history,
            selected_igdb_report_service=cast(
                SelectedIgdbResearchReportService, report_service
            ),
        )
    )
    intent_id = _create_intent(client)

    response = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["history_capture"] == "save_failed"
    assert payload["warnings"][-1] == {
        "category": "report_history_capture",
        "message": (
            "The report was generated successfully, but it could not be saved to "
            "automatic-report history."
        ),
    }
    assert len(report_service.calls) == 1
    assert history.list().reports == ()


def test_second_active_parent_intent_and_hostile_request_shapes_fail_closed(
    tmp_path: Path,
) -> None:
    client, _history, report_service = _client(tmp_path)
    intent_id = _create_intent(client)
    duplicate = client.post(f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents")
    assert duplicate.status_code == 409
    assert duplicate.json()["errors"][0]["category"] == (
        "research_report_regeneration_unavailable"
    )

    hostile = (
        client.post(f"{_RUN_PATH}?extra=1", json={"regeneration_intent_id": intent_id}),
        client.post(
            _RUN_PATH,
            content=(
                '{"regeneration_intent_id":"'
                + intent_id
                + '","regeneration_intent_id":"'
                + intent_id
                + '"}'
            ),
            headers={"Content-Type": "application/json"},
        ),
        client.post(
            _RUN_PATH,
            content=json.dumps({"extra": 1, "regeneration_intent_id": intent_id}),
            headers={"Content-Type": "application/json"},
        ),
        client.post(
            _RUN_PATH,
            content=json.dumps({"regeneration_intent_id": intent_id}),
            headers={"Content-Type": "text/plain"},
        ),
        client.post(_RUN_PATH, json={}),
        client.post(
            _RUN_PATH,
            content=json.dumps({"regeneration_intent_id": intent_id}),
            headers={
                "Content-Type": "application/json",
                "Content-Encoding": "gzip",
            },
        ),
        client.post(
            _RUN_PATH,
            content='{"regeneration_intent_id":NaN}',
            headers={"Content-Type": "application/json"},
        ),
        client.post(
            _RUN_PATH,
            content=b'{"regeneration_intent_id":"\xff"}',
            headers={"Content-Type": "application/json"},
        ),
    )
    assert [response.status_code for response in hostile] == [400] * 8
    assert all(
        response.json()["errors"][0]["category"] == "input_validation"
        for response in hostile
    )
    assert report_service.calls == []
    assert all(response.headers["cache-control"] == "no-store" for response in hostile)
    too_large = client.post(
        _RUN_PATH,
        content=b"x" * (64 * 1024 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert too_large.status_code == 413
    assert too_large.json()["errors"][0]["category"] == "source_response_too_large"
    assert report_service.calls == []

    valid = client.post(_RUN_PATH, json={"regeneration_intent_id": intent_id})
    assert valid.status_code == 200
    assert len(report_service.calls) == 1


@pytest.mark.parametrize("case", ("query", "body"))
def test_intent_creation_accepts_no_query_body_or_content_type(
    tmp_path: Path,
    case: str,
) -> None:
    client, _history, report_service = _client(tmp_path)
    path = f"{_HISTORY_PATH}/{_PARENT_REPORT_ID}/regeneration-intents"
    response = (
        client.post(f"{path}?extra=1")
        if case == "query"
        else client.post(
            path,
            content="{}",
            headers={"Content-Type": "application/json"},
        )
    )
    assert response.status_code == 400
    assert response.json()["errors"][0]["category"] == "report_history_input"
    assert report_service.calls == []
