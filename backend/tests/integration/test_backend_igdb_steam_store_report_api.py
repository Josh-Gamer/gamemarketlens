from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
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
    OpenAISelectedIgdbSteamStoreFactExtractionContent,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_SUMMARY_LOCATOR,
    STEAM_ABOUT_TEXT_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportError,
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import SteamStoreHttpResponse

_NOW = datetime(2026, 8, 7, tzinfo=UTC)
_PATH = "/api/research-reports/igdb-steam-store-profile"
_REQUEST = {
    "igdb_id": 1942,
    "selected_title": "Hades",
    "steam_app_id": 1_145_360,
    "steam_expected_title": "Hades",
    "research_object_revision": 9,
}
_HTML = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "research_reports"
    / "steam_store_product_page_valid.html"
).read_text(encoding="utf-8")
_MULTI_HEADING_HTML = (
    '<!DOCTYPE html><html lang="en"><head>'
    '<link rel="canonical" '
    'href="https://store.steampowered.com/app/1145360/hades/">'
    '<meta property="og:url" '
    'content="https://store.steampowered.com/app/1145360/hades/">'
    '</head><body><div class="apphub_AppName">Hades</div>'
    '<div class="game_description_snippet">Bounded synthetic short copy.</div>'
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>Synthetic opening.</p><h3>Feature One</h3>"
    "<div>Synthetic detail.</div><h4></h4><h6>Feature Two</h6>"
    "<p>Synthetic closing.</p></div></body></html>"
)


def _assert_bound_report_selection_format(text_format: object) -> None:
    assert isinstance(text_format, type)
    assert issubclass(text_format, OpenAIReportFactSelectionContent)
    assert text_format is not OpenAIReportFactSelectionContent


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


def _igdb_profile(title: str = "Hades") -> ProjectedIgdbGameProfile:
    synthetic = title != "Hades"
    return project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": title,
                "url": (
                    "https://www.igdb.com/games/synthetic-arena"
                    if synthetic
                    else "https://www.igdb.com/games/hades"
                ),
                "summary": (
                    "A tactical synthetic expedition."
                    if synthetic
                    else "A bounded third-party profile summary."
                ),
                "storyline": "Escape the Underworld through repeated runs.",
                "genres": [{"name": "Rogue-like"}],
                "game_modes": [{"name": "Single player"}],
                "themes": [{"name": "Action"}],
                "player_perspectives": [{"name": "Bird view"}],
                "game_type": {"type": "Main Game"},
                "game_status": {"status": "Released"},
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [
                    {
                        "developer": True,
                        "publisher": True,
                        "company": {"name": "Supergiant Games"},
                    }
                ],
                "platforms": [{"name": "PC"}],
                "first_release_date": 1_595_203_200,
                "release_dates": [],
            }
        ],
        1942,
        retrieved_at=_NOW,
    )


def _steam_projection(title: str = "Hades") -> SteamStoreProductPageProjectionV1:
    html = _HTML
    if title != "Hades":
        html = (
            '<!DOCTYPE html><html lang="en"><head>'
            '<link rel="canonical" '
            'href="https://store.steampowered.com/app/1145360/synthetic_arena/">'
            '<meta property="og:url" '
            'content="https://store.steampowered.com/app/1145360/synthetic_arena/">'
            f'</head><body><div class="apphub_AppName">{title}</div>'
            '<div class="game_description_snippet">'
            "A tactical synthetic expedition.</div>"
            '<div id="game_area_description"><h2>About This Game</h2>'
            "<p>Lead a bounded synthetic expedition through shifting arenas.</p>"
            "</div></body></html>"
        )
    return project_steam_store_html(
        html,
        steam_app_id=1_145_360,
        expected_title=title,
        retrieved_at=_NOW,
    )


class FakeIgdbSource:
    def __init__(
        self,
        events: list[str],
        *,
        title: str = "Hades",
        error: IgdbGameProfileSourceError | None = None,
    ) -> None:
        self.events = events
        self.title = title
        self.error = error
        self.calls: list[int] = []

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.events.append("igdb")
        self.calls.append(igdb_id)
        if self.error is not None:
            raise self.error
        return _igdb_profile(self.title)


class FakeSteamSource:
    def __init__(
        self,
        events: list[str],
        *,
        title: str = "Hades",
        error: SteamStoreProductPageError | None = None,
    ) -> None:
        self.events = events
        self.title = title
        self.error = error
        self.calls: list[tuple[int, str]] = []

    async def acquire(
        self, steam_app_id: int, expected_title: str
    ) -> SteamStoreProductPageProjectionV1:
        self.events.append("steam")
        self.calls.append((steam_app_id, expected_title))
        if self.error is not None:
            raise self.error
        return _steam_projection(self.title)


class _SyntheticSteamTransport:
    def __init__(self, source_text: str, events: list[str]) -> None:
        self.source_text = source_text
        self.events = events
        self.calls: list[int] = []

    async def fetch_product_page(self, steam_app_id: int) -> SteamStoreHttpResponse:
        self.events.append("steam")
        self.calls.append(steam_app_id)
        body = self.source_text.encode("utf-8")
        return SteamStoreHttpResponse(
            status_code=200,
            content_type="text/html; charset=utf-8",
            content_encoding="identity",
            content_length=str(len(body)),
            body=body,
        )


class TwoSourceExtractor:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls = 0
        self.sources: tuple[ValidatedProjectedSourceMaterial, ...] | None = None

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
        self.events.append("extract")
        self.calls += 1
        self.sources = sources
        assert [source.material.source_record.source_type for source in sources] == [
            "igdb_game_profile",
            "steam_store_app_page",
        ]
        igdb_id = sources[0].material.source_record.source_id
        steam_id = sources[1].material.source_record.source_id
        return FactExtractionResult(
            facts=(
                FactDraft(
                    fact_type="product_positioning",
                    subject="Hades profile positioning",
                    statement="The IGDB summary describes a bounded game profile.",
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=igdb_id,
                            locator=IGDB_SUMMARY_LOCATOR,
                        ),
                    ),
                ),
                FactDraft(
                    fact_type="product_positioning",
                    subject="Hades Store positioning",
                    statement="The Store snippet presents an Underworld escape.",
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=steam_id,
                            locator=STEAM_SHORT_DESCRIPTION_LOCATOR,
                        ),
                    ),
                ),
                FactDraft(
                    fact_type="core_experience",
                    subject="Hades Store experience",
                    statement="The Store About copy describes a rogue-like crawler.",
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=steam_id,
                            locator=STEAM_ABOUT_TEXT_LOCATOR,
                        ),
                    ),
                ),
            )
        )


class FirstTwoSelector:
    def __init__(self, events: list[str]) -> None:
        self.events = events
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
        self.events.append("select")
        self.calls += 1
        return ReportFactSelectionPlan(
            primary_fact_ids=tuple(
                candidate.fact_id for candidate in primary_candidates[:2]
            )
        )


def _service(
    *,
    settings: AppSettings | None = None,
    igdb_title: str = "Hades",
    igdb_error: IgdbGameProfileSourceError | None = None,
    steam_error: SteamStoreProductPageError | None = None,
) -> tuple[
    SelectedIgdbSteamResearchReportService,
    FakeIgdbSource,
    FakeSteamSource,
    TwoSourceExtractor,
    FirstTwoSelector,
    list[str],
]:
    events: list[str] = []
    igdb = FakeIgdbSource(events, title=igdb_title, error=igdb_error)
    steam = FakeSteamSource(events, error=steam_error)
    extractor = TwoSourceExtractor(events)
    selector = FirstTwoSelector(events)

    def providers(
        _settings: AppSettings,
    ) -> tuple[TwoSourceExtractor, FirstTwoSelector]:
        events.append("provider_preflight")
        return extractor, selector

    service = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        settings or _settings(),
        provider_factory=providers,
    )
    return service, igdb, steam, extractor, selector, events


def _real_parser_service(
    source_text: str,
) -> tuple[
    SelectedIgdbSteamResearchReportService,
    _SyntheticSteamTransport,
    TwoSourceExtractor,
    FirstTwoSelector,
    list[str],
]:
    events: list[str] = []
    igdb = FakeIgdbSource(events)
    transport = _SyntheticSteamTransport(source_text, events)
    steam = SteamStoreProductPageService(transport, utc_clock=lambda: _NOW)
    extractor = TwoSourceExtractor(events)
    selector = FirstTwoSelector(events)

    def providers(
        _settings_value: AppSettings,
    ) -> tuple[TwoSourceExtractor, FirstTwoSelector]:
        events.append("provider_preflight")
        return extractor, selector

    service = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        _settings(),
        provider_factory=providers,
    )
    return service, transport, extractor, selector, events


def test_api_returns_exact_atomic_two_source_contract() -> None:
    service, igdb, steam, extractor, selector, events = _service()
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    assert len(response.content) < 1_048_576
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert list(payload) == ["data", "warnings", "errors"]
    assert payload["warnings"] == payload["errors"] == []
    data = payload["data"]
    assert list(data) == [
        "operation",
        "research_sources",
        "coverage",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "history_capture",
    ]
    assert data["history_capture"] == "not_configured"
    assert data["operation"] == "research_report_igdb_steam_store_profile_run"
    assert list(data["research_sources"]) == [
        "igdb_game_profile",
        "steam_store_product_page",
    ]
    assert data["research_sources"] == {
        "igdb_game_profile": {
            "provider": "igdb",
            "source_game_id": 1942,
            "title": "Hades",
        },
        "steam_store_product_page": {
            "provider": "steam_store",
            "steam_app_id": 1_145_360,
            "title": "Hades",
            "canonical_url": ("https://store.steampowered.com/app/1145360/hades/"),
        },
    }
    assert data["coverage"] == {
        "report_label": "Limited multi-source research report",
        "source_count": 2,
        "collected_dimensions": [
            "identity_and_profile_metadata",
            "official_product_description",
        ],
        "not_collected_dimensions": [
            "player_feedback",
            "competitor_context",
            "recent_official_developments",
            "commercial_market_context",
        ],
        "independent_triangulation": False,
    }
    export = data["json_export"]
    assert export["research_object"]["canonical_source"] == "IGDB"
    assert export["research_object"]["revision"] == 9
    assert [record["source_type"] for record in export["source_records"]] == [
        "igdb_game_profile",
        "steam_store_app_page",
    ]
    assert data["rendered_markdown"] == export["markdown"]
    assert "Limited multi-source research report" in export["markdown"]
    assert "not independent" in export["markdown"]
    assert data["run_metadata"]["provider"] == "openai"
    assert data["run_metadata"]["provider_mode"] == "online"
    assert data["run_metadata"]["provider_call_count"] == 2
    assert events == [
        "provider_preflight",
        "igdb",
        "steam",
        "extract",
        "select",
    ]
    assert igdb.calls == [1942]
    assert steam.calls == [(1_145_360, "Hades")]
    assert extractor.calls == selector.calls == 1


def test_direct_g9b_projects_content_headings_through_the_real_source_service() -> None:
    service, transport, extractor, selector, events = _real_parser_service(
        _MULTI_HEADING_HTML
    )
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_steam_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    assert len(response.content) < 1_048_576
    data = response.json()["data"]
    assert data["operation"] == "research_report_igdb_steam_store_profile_run"
    assert data["run_metadata"]["provider_call_count"] == 2
    assert [
        record["source_type"] for record in data["json_export"]["source_records"]
    ] == [
        "igdb_game_profile",
        "steam_store_app_page",
    ]
    assert transport.calls == [1_145_360]
    assert extractor.calls == selector.calls == 1
    assert events == [
        "provider_preflight",
        "igdb",
        "steam",
        "extract",
        "select",
    ]
    assert extractor.sources is not None
    steam_source = extractor.sources[1]
    about_segments = [
        segment.text
        for segment in steam_source.unstructured_segments
        if segment.locator == STEAM_ABOUT_TEXT_LOCATOR
    ]
    assert about_segments == [
        "Synthetic opening.\n"
        "Feature One\n"
        "Synthetic detail.\n"
        "Feature Two\n"
        "Synthetic closing."
    ]
    assert data["json_export"]["source_records"][1] == (
        steam_source.material.source_record.model_dump(mode="json")
    )
    assert "<!DOCTYPE html>" not in response.text
    assert _MULTI_HEADING_HTML not in response.text


@pytest.mark.parametrize(
    "about_html",
    [
        "<h2>Feature One</h2><p>Body.</p>",
        ("<h2>About This Game</h2><p>Body.</p><h3>About This Game</h3>"),
        "<h2>Preface</h2><h3>About This Game</h3><p>Body.</p>",
    ],
    ids=["missing-marker", "duplicate-marker", "pre-marker-content"],
)
def test_direct_g9b_rejects_invalid_about_heading_structure_before_providers(
    about_html: str,
) -> None:
    source = _MULTI_HEADING_HTML.replace(
        (
            "<h2>About This Game</h2><p>Synthetic opening.</p>"
            "<h3>Feature One</h3><div>Synthetic detail.</div><h4></h4>"
            "<h6>Feature Two</h6><p>Synthetic closing.</p>"
        ),
        about_html,
    )
    service, transport, extractor, selector, events = _real_parser_service(source)
    client = TestClient(
        create_app(settings=_settings(), selected_igdb_steam_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "source_structure_changed",
                "message": "The Steam Store About heading contract changed.",
                "field": None,
            }
        ],
    }
    assert transport.calls == [1_145_360]
    assert extractor.calls == selector.calls == 0
    assert events == ["provider_preflight", "igdb", "steam"]
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert source not in response.text


def test_default_selected_provider_accepts_similar_source_local_positioning() -> None:
    events: list[str] = []
    igdb = FakeIgdbSource(events, title="Synthetic Arena")
    steam = FakeSteamSource(events, title="Synthetic Arena")
    openai_client = SelectedProfileOpenAIClient("g9b_source_local")
    service = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )
    request = {
        **_REQUEST,
        "selected_title": "Synthetic Arena",
        "steam_expected_title": "Synthetic Arena",
    }

    response = client.post(_PATH, json=request)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["run_metadata"]["provider_call_count"] == 2
    assert data["run_metadata"]["extractor_prompt_version"] == (
        "openai-research-selected-profile-fact-extractor-v2"
    )
    extracted = [
        fact
        for fact in data["json_export"]["structured_facts"]
        if fact["subject"].startswith("Synthetic")
        and fact["fact_type"] == "product_positioning"
    ]
    assert len(extracted) == 2
    assert all(len(fact["source_references"]) == 1 for fact in extracted)
    assert len({fact["source_references"][0]["source_id"] for fact in extracted}) == 2
    assert events == ["igdb", "steam"]
    assert [call["stage"] for call in openai_client.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert openai_client.responses.calls[0]["text_format"] is (
        OpenAISelectedIgdbSteamStoreFactExtractionContent
    )
    _assert_bound_report_selection_format(
        openai_client.responses.calls[1]["text_format"]
    )
    assert all(call["store"] is False for call in openai_client.responses.calls)


def test_default_selected_provider_rejects_cross_source_merge_atomically() -> None:
    events: list[str] = []
    igdb = FakeIgdbSource(events, title="Synthetic Arena")
    steam = FakeSteamSource(events, title="Synthetic Arena")
    openai_client = SelectedProfileOpenAIClient("g9b_multi_reference")
    service = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )
    request = {
        **_REQUEST,
        "selected_title": "Synthetic Arena",
        "steam_expected_title": "Synthetic Arena",
    }

    response = client.post(_PATH, json=request)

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
    assert events == ["igdb", "steam"]
    assert [call["stage"] for call in openai_client.responses.calls] == ["extraction"]
    assert openai_client.responses.calls[0]["store"] is False
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert re.search(r"fact-[0-9a-f]{12}", response.text) is None
    assert "claim-" not in response.text
    assert "Merged synthetic positioning" not in response.text


@pytest.mark.parametrize(
    "mode",
    ["g9b_about_observed_overflow", "g9b_about_positioning_overflow"],
)
def test_default_selected_provider_rejects_about_slot_overflow_atomically(
    mode: SelectedProfileOutputMode,
) -> None:
    events: list[str] = []
    openai_client = SelectedProfileOpenAIClient(mode)
    service = SelectedIgdbSteamResearchReportService(
        FakeIgdbSource(events, title="Synthetic Arena"),
        FakeSteamSource(events, title="Synthetic Arena"),
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )
    request = {
        **_REQUEST,
        "selected_title": "Synthetic Arena",
        "steam_expected_title": "Synthetic Arena",
    }

    response = client.post(_PATH, json=request)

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
    assert events == ["igdb", "steam"]
    assert [call["stage"] for call in openai_client.responses.calls] == ["extraction"]
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text


def test_default_selected_provider_accepts_lawful_about_slot_maximum() -> None:
    events: list[str] = []
    openai_client = SelectedProfileOpenAIClient("g9b_about_lawful_max")
    service = SelectedIgdbSteamResearchReportService(
        FakeIgdbSource(events, title="Synthetic Arena"),
        FakeSteamSource(events, title="Synthetic Arena"),
        _settings(),
        openai_client=openai_client,
    )
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )
    request = {
        **_REQUEST,
        "selected_title": "Synthetic Arena",
        "steam_expected_title": "Synthetic Arena",
    }

    response = client.post(_PATH, json=request)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["run_metadata"]["provider_call_count"] == 2
    extracted = [
        fact
        for fact in data["json_export"]["structured_facts"]
        if fact["subject"].startswith("Synthetic About")
    ]
    assert [fact["fact_type"] for fact in extracted] == [
        "product_positioning",
        "product_positioning",
        "core_experience",
    ]
    assert events == ["igdb", "steam"]
    assert [call["stage"] for call in openai_client.responses.calls] == [
        "extraction",
        "selection",
    ]


def test_service_preflight_and_source_failures_publish_nothing_downstream() -> None:
    unconfigured, igdb, steam, extractor, selector, events = _service(
        settings=_settings(configured=False)
    )
    request = SelectedIgdbSteamResearchReportRequest.model_validate(_REQUEST)
    with pytest.raises(ResearchReportPipelineError) as configuration:
        asyncio.run(unconfigured.run(request))
    assert configuration.value.kind == "provider_configuration"
    assert events == []
    assert igdb.calls == []
    assert steam.calls == []
    assert extractor.calls == selector.calls == 0

    drifted, _igdb, steam, extractor, selector, events = _service(
        igdb_title="Different Title"
    )
    with pytest.raises(SelectedIgdbSteamResearchReportError):
        asyncio.run(drifted.run(request))
    assert events == ["provider_preflight", "igdb"]
    assert steam.calls == []
    assert extractor.calls == selector.calls == 0

    steam_failure, _igdb, steam, extractor, selector, events = _service(
        steam_error=SteamStoreProductPageError(
            "source_timeout",
            "The bounded Steam Store request exceeded its timeout.",
            504,
        )
    )
    with pytest.raises(SteamStoreProductPageError):
        asyncio.run(steam_failure.run(request))
    assert events == ["provider_preflight", "igdb", "steam"]
    assert steam.calls == [(1_145_360, "Hades")]
    assert extractor.calls == selector.calls == 0


@pytest.mark.parametrize(
    "mutation",
    [
        {"steam_app_id": True},
        {"steam_app_id": "1145360"},
        {"steam_app_id": 1.0},
        {"research_object_revision": False},
        {"unexpected": "field"},
    ],
)
def test_api_rejects_non_strict_or_extra_request_fields_without_running(
    mutation: dict[str, object],
) -> None:
    service, igdb, steam, extractor, selector, _events = _service()
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )
    request = {**_REQUEST, **mutation}

    response = client.post(_PATH, json=request)

    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["category"] == "research_report_input"
    assert igdb.calls == []
    assert steam.calls == []
    assert extractor.calls == selector.calls == 0


@pytest.mark.parametrize(
    "mutation",
    [
        {"igdb_id": 0},
        {"steam_app_id": 0},
        {"steam_app_id": 4_294_967_296},
        {"research_object_revision": 0},
        {"selected_title": ""},
        {"selected_title": "x" * 181},
        {"steam_expected_title": ""},
        {"steam_expected_title": "界" * 181},
        {"source_url": "https://store.steampowered.com/app/1145360/"},
    ],
)
def test_api_rejects_bounds_and_browser_supplied_url_before_service(
    mutation: dict[str, object],
) -> None:
    service, igdb, steam, extractor, selector, _events = _service()
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )

    response = client.post(_PATH, json={**_REQUEST, **mutation})

    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["errors"][0]["category"] == "research_report_input"
    assert igdb.calls == []
    assert steam.calls == []
    assert extractor.calls == selector.calls == 0


def test_api_rejects_query_multipart_and_missing_keys_before_service() -> None:
    service, igdb, steam, extractor, selector, _events = _service()
    client = TestClient(
        create_app(
            settings=_settings(),
            selected_igdb_steam_report_service=service,
        )
    )

    query = client.post(f"{_PATH}?url=https://example.com", json=_REQUEST)
    multipart = client.post(
        _PATH,
        files={"payload": ("request.json", b"{}", "application/json")},
    )
    missing = client.post(
        _PATH,
        json={key: value for key, value in _REQUEST.items() if key != "steam_app_id"},
    )

    for response in (query, multipart, missing):
        assert response.status_code == 400
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["data"] is None
        assert response.json()["errors"][0]["category"] == "research_report_input"
    assert igdb.calls == []
    assert steam.calls == []
    assert extractor.calls == selector.calls == 0


def test_route_inventory_and_health_include_g10b_capabilities() -> None:
    app = create_app(settings=_settings(configured=False))
    client = TestClient(app)
    method_paths = {
        (method, route.path)
        for route in cast(Any, app).routes
        for method in getattr(route, "methods", set())
        if route.path.startswith("/api/")
    }

    assert len(method_paths) == 16
    assert ("POST", _PATH) in method_paths
    capabilities = client.get("/api/health").json()["data"]["capabilities"]
    assert capabilities[-10:-8] == [
        "research_report_igdb_steam_store_player_feedback_run",
        "research_report_igdb_steam_store_player_feedback_browser_page_handoff",
    ]
    assert capabilities[-8:-4] == [
        "research_report_history_capture",
        "research_report_history_list",
        "research_report_history_read",
        "research_report_history_delete",
    ]
    assert capabilities[-4:] == [
        "research_report_regeneration_intent_create",
        "research_report_regeneration_direct_run",
        "research_report_regeneration_steam_store_browser_rehandoff",
        "research_report_regeneration_player_feedback_browser_rehandoff",
    ]
    assert len(capabilities) == 16
