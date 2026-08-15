from __future__ import annotations

import json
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
from test_backend_igdb_steam_store_report_api import (
    FakeIgdbSource,
    FakeSteamSource,
    FirstTwoSelector,
    TwoSourceExtractor,
    _settings,
)

from game_market_intel.api.app import create_app
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.source_projection import (
    STEAM_ABOUT_TEXT_LOCATOR,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportService,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    SteamBrowserHandoffCoordinator,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)

_PATH = "/api/research-reports/igdb-steam-store-profile/user-page"
_DIRECT_PATH = "/api/research-reports/igdb-steam-store-profile"
_REQUEST = {
    "igdb_id": 1942,
    "selected_title": "Hades",
    "steam_app_id": 1_145_360,
    "steam_expected_title": "Hades",
    "research_object_revision": 9,
}
_FINAL_URL = "https://store.steampowered.com/app/1145360/hades/"
_CAPSULE = (
    '<!DOCTYPE html><html lang="en"><head>'
    f'<link rel="canonical" href="{_FINAL_URL}">'
    f'<meta property="og:url" content="{_FINAL_URL}">'
    '</head><body><div class="apphub_AppName">Hades</div>'
    '<div class="game_description_snippet">Defy the god of the dead.</div>'
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>Hades is a rogue-like dungeon crawler.</p></div></body></html>"
)
BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
_PARSER_PARITY_MANIFEST = (
    REPOSITORY_ROOT
    / "webextension"
    / "test-fixtures"
    / "parser-parity"
    / "manifest.json"
)
_SYNTHETIC_REQUEST = {
    **_REQUEST,
    "selected_title": "Synthetic Arena",
    "steam_expected_title": "Synthetic Arena",
}
_SYNTHETIC_CAPSULE = (
    '<!DOCTYPE html><html lang="en"><head>'
    '<link rel="canonical" '
    'href="https://store.steampowered.com/app/1145360/synthetic_arena/">'
    '<meta property="og:url" '
    'content="https://store.steampowered.com/app/1145360/synthetic_arena/">'
    '</head><body><div class="apphub_AppName">Synthetic Arena</div>'
    '<div class="game_description_snippet">'
    "A tactical synthetic expedition.</div>"
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>Lead a bounded synthetic expedition through shifting arenas.</p>"
    "</div></body></html>"
)


class _Tokens:
    def __init__(self) -> None:
        self.value = 0

    def __call__(self, size: int) -> bytes:
        self.value += 1
        return bytes([self.value]) * size


def _runtime(
    *, browser_preflight_error: bool = False
) -> tuple[
    TestClient,
    SteamBrowserHandoffCoordinator,
    FakeIgdbSource,
    FakeSteamSource,
    TwoSourceExtractor,
    FirstTwoSelector,
    list[str],
]:
    events: list[str] = []
    coordinator = SteamBrowserHandoffCoordinator(
        monotonic_clock=lambda: 100.0,
        utc_clock=lambda: datetime(2026, 8, 7, 12, 0, tzinfo=UTC),
        token_bytes=_Tokens(),
    )
    igdb = FakeIgdbSource(events)
    steam = FakeSteamSource(
        events,
        error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser. "
            "No redirect was followed and no challenge was automated.",
            409,
        ),
    )
    extractor = TwoSourceExtractor(events)
    selector = FirstTwoSelector(events)

    def providers(_settings_value: Any) -> tuple[TwoSourceExtractor, FirstTwoSelector]:
        events.append("provider_preflight")
        return extractor, selector

    direct = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        _settings(),
        provider_factory=providers,
        handoff_coordinator=coordinator,
    )

    def browser_providers() -> tuple[
        StructuredFactExtractor, ResearchReportSynthesizer
    ]:
        if browser_preflight_error:
            raise ResearchReportPipelineError(
                "The research-report provider is not configured.",
                kind="provider_configuration",
            )
        return direct.preflight_providers()

    browser = SelectedIgdbSteamBrowserResearchReportService(
        igdb,
        coordinator,
        browser_providers,
        direct.run_guard,
        utc_clock=lambda: datetime(2026, 8, 7, 12, 1, tzinfo=UTC),
    )
    app = create_app(
        settings=_settings(),
        selected_igdb_steam_report_service=direct,
        steam_browser_handoff_coordinator=coordinator,
        selected_igdb_steam_browser_report_service=browser,
    )
    return TestClient(app), coordinator, igdb, steam, extractor, selector, events


def _selected_runtime(
    mode: SelectedProfileOutputMode,
) -> tuple[
    TestClient,
    SteamBrowserHandoffCoordinator,
    SelectedProfileOpenAIClient,
    list[str],
]:
    events: list[str] = []
    coordinator = SteamBrowserHandoffCoordinator(
        monotonic_clock=lambda: 100.0,
        utc_clock=lambda: datetime(2026, 8, 7, 12, 0, tzinfo=UTC),
        token_bytes=_Tokens(),
    )
    igdb = FakeIgdbSource(events, title="Synthetic Arena")
    steam = FakeSteamSource(
        events,
        title="Synthetic Arena",
        error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser. "
            "No redirect was followed and no challenge was automated.",
            409,
        ),
    )
    openai_client = SelectedProfileOpenAIClient(mode)
    direct = SelectedIgdbSteamResearchReportService(
        igdb,
        steam,
        _settings(),
        openai_client=openai_client,
        handoff_coordinator=coordinator,
    )
    browser = SelectedIgdbSteamBrowserResearchReportService(
        igdb,
        coordinator,
        direct.preflight_providers,
        direct.run_guard,
        utc_clock=lambda: datetime(2026, 8, 7, 12, 1, tzinfo=UTC),
    )
    app = create_app(
        settings=_settings(),
        selected_igdb_steam_report_service=direct,
        steam_browser_handoff_coordinator=coordinator,
        selected_igdb_steam_browser_report_service=browser,
    )
    return TestClient(app), coordinator, openai_client, events


def _selected_grant_and_begin(client: TestClient) -> dict[str, Any]:
    grant = client.post(_DIRECT_PATH, json=_SYNTHETIC_REQUEST)
    assert grant.status_code == 409
    assert grant.json()["errors"][0]["category"] == "source_age_gate_required"
    begin = client.post(
        _PATH,
        json={"handoff_stage": "begin", **_SYNTHETIC_REQUEST},
    )
    assert begin.status_code == 200
    return cast(dict[str, Any], begin.json()["data"])


def _selected_submit_payload(pairing: dict[str, Any]) -> dict[str, Any]:
    return {
        "handoff_stage": "submit",
        **_SYNTHETIC_REQUEST,
        "pairing_id": pairing["pairing_id"],
        "pairing_token": pairing["pairing_token"],
        "bridge_nonce": pairing["bridge_nonce"],
        "capture_method": "webextension_active_tab",
        "capture_protocol": CAPTURE_PROTOCOL,
        "page_url": ("https://store.steampowered.com/app/1145360/synthetic_arena/"),
        "page_html": _SYNTHETIC_CAPSULE,
    }


def _grant(client: TestClient) -> None:
    response = client.post(_DIRECT_PATH, json=_REQUEST)
    assert response.status_code == 409
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["errors"] == [
        {
            "category": "source_age_gate_required",
            "message": (
                "Steam requires user-completed age verification in a normal browser. "
                "No redirect was followed and no challenge was automated."
            ),
            "field": None,
        }
    ]


def _begin(client: TestClient) -> dict[str, Any]:
    response = client.post(
        _PATH,
        content=json.dumps(
            {"handoff_stage": "begin", **_REQUEST},
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()["data"]
    assert isinstance(data, dict)
    return cast(dict[str, Any], data)


def _submit_payload(pairing: dict[str, Any]) -> dict[str, Any]:
    return {
        "handoff_stage": "submit",
        **_REQUEST,
        "pairing_id": pairing["pairing_id"],
        "pairing_token": pairing["pairing_token"],
        "bridge_nonce": pairing["bridge_nonce"],
        "capture_method": "webextension_active_tab",
        "capture_protocol": CAPTURE_PROTOCOL,
        "page_url": _FINAL_URL,
        "page_html": _CAPSULE,
    }


def _shared_capsule(case_id: str) -> str:
    manifest = cast(
        dict[str, Any],
        json.loads(_PARSER_PARITY_MANIFEST.read_text(encoding="utf-8")),
    )
    cases = cast(list[dict[str, Any]], manifest["cases"])
    matches = [case for case in cases if case["case_id"] == case_id]
    assert len(matches) == 1
    fixture_case = matches[0]
    inline = fixture_case.get("expected_capsule_inline")
    file_name = fixture_case.get("expected_capsule")
    assert (inline is None) != (file_name is None)
    if inline is not None:
        assert isinstance(inline, str)
        return inline
    assert isinstance(file_name, str)
    stored = (_PARSER_PARITY_MANIFEST.parent / file_name).read_text(encoding="utf-8")
    assert stored.endswith("\n")
    assert "\r" not in stored
    return stored[:-1]


def test_exact_age_gate_begin_submit_flow_is_atomic_and_distinct() -> None:
    client, coordinator, igdb, steam, extractor, selector, events = _runtime()
    _grant(client)
    assert events == ["provider_preflight", "igdb", "steam"]
    pairing = _begin(client)

    assert list(pairing) == [
        "operation",
        "pairing_id",
        "pairing_token",
        "bridge_nonce",
        "expires_at",
        "capture_protocol",
        "research_object",
    ]
    assert pairing["operation"] == (
        "research_report_igdb_steam_store_browser_page_pairing"
    )
    assert len(pairing["pairing_id"]) == 22
    assert len(pairing["pairing_token"]) == 43
    assert len(pairing["bridge_nonce"]) == 22
    assert pairing["expires_at"] == "2026-08-07T12:10:00Z"
    assert pairing["capture_protocol"] == CAPTURE_PROTOCOL
    assert pairing["research_object"] == _REQUEST
    assert events == ["provider_preflight", "igdb", "steam"]

    response = client.post(_PATH, json=_submit_payload(pairing))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["warnings"] == payload["errors"] == []
    data = payload["data"]
    assert list(data) == [
        "operation",
        "research_sources",
        "coverage",
        "source_handoff",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "history_capture",
    ]
    assert data["history_capture"] == "not_configured"
    assert data["operation"] == "research_report_igdb_steam_store_browser_page_run"
    assert list(data["research_sources"]) == [
        "igdb_game_profile",
        "steam_store_product_page",
    ]
    assert data["source_handoff"] == {
        "method": "webextension_active_tab",
        "capture_protocol": "steam_store_browser_parser_capsule_v1",
        "explicit_user_action": "send_current_steam_page",
        "user_completion_attestation": "manual_provider_access_outside_gmi",
        "backend_fetched_accepted_page": False,
        "challenge_automation_performed": False,
        "cookie_or_account_state_imported": False,
        "raw_capture_retained": False,
    }
    records = data["json_export"]["source_records"]
    assert [record["source_type"] for record in records] == [
        "igdb_game_profile",
        "steam_store_app_page",
    ]
    assert "manually completed provider access outside GMI" in records[1]["reuse_note"]
    assert "raw capsule was not retained" in records[1]["reuse_note"]
    assert data["run_metadata"]["provider_call_count"] == 2
    assert events == [
        "provider_preflight",
        "igdb",
        "steam",
        "provider_preflight",
        "igdb",
        "extract",
        "select",
    ]
    assert igdb.calls == [1942, 1942]
    assert steam.calls == [(1_145_360, "Hades")]
    assert extractor.calls == selector.calls == 1

    replay = client.post(_PATH, json=_submit_payload(pairing))
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")
    assert pairing["pairing_token"] not in replay.text
    assert _CAPSULE not in replay.text
    assert pairing["pairing_token"] not in repr(coordinator.__dict__)


def test_browser_submit_accepts_shared_multi_heading_capsule_without_retention() -> (
    None
):
    client, coordinator, igdb, steam, extractor, selector, events = _runtime()
    _grant(client)
    pairing = _begin(client)
    payload = _submit_payload(pairing)
    capsule = _shared_capsule("accepted-about-content-headings").replace(
        "Synthetic Quest", "Hades"
    )
    payload["page_html"] = capsule

    response = client.post(_PATH, json=payload)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["operation"] == "research_report_igdb_steam_store_browser_page_run"
    assert list(data["research_sources"]) == [
        "igdb_game_profile",
        "steam_store_product_page",
    ]
    assert data["run_metadata"]["provider_call_count"] == 2
    assert data["source_handoff"]["raw_capture_retained"] is False
    assert data["source_handoff"]["backend_fetched_accepted_page"] is False
    assert extractor.sources is not None
    assert [
        segment.text
        for segment in extractor.sources[1].unstructured_segments
        if segment.locator == STEAM_ABOUT_TEXT_LOCATOR
    ] == [
        "Opening paragraph.\n"
        "Feature One\n"
        "First detail.\n"
        "Feature Two\n"
        "Closing paragraph."
    ]
    assert events == [
        "provider_preflight",
        "igdb",
        "steam",
        "provider_preflight",
        "igdb",
        "extract",
        "select",
    ]
    assert igdb.calls == [1942, 1942]
    assert steam.calls == [(1_145_360, "Hades")]
    assert extractor.calls == selector.calls == 1
    assert capsule not in response.text
    assert capsule not in repr(coordinator.__dict__)

    replay = client.post(_PATH, json=payload)
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")


def test_browser_submit_uses_selected_source_local_extraction_contract() -> None:
    client, coordinator, openai_client, events = _selected_runtime("g9b_source_local")
    pairing = _selected_grant_and_begin(client)

    response = client.post(_PATH, json=_selected_submit_payload(pairing))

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
    assert [call["stage"] for call in openai_client.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert all(call["store"] is False for call in openai_client.responses.calls)
    assert events == ["igdb", "steam", "igdb"]
    assert _SYNTHETIC_CAPSULE not in repr(coordinator.__dict__)
    assert _SYNTHETIC_CAPSULE not in repr(openai_client.responses.__dict__)


@pytest.mark.parametrize(
    "mode",
    ["g9b_multi_reference", "g9b_about_observed_overflow"],
)
def test_browser_submit_consumes_pairing_before_selected_output_failure(
    mode: SelectedProfileOutputMode,
) -> None:
    client, coordinator, openai_client, events = _selected_runtime(mode)
    pairing = _selected_grant_and_begin(client)
    submit_payload = _selected_submit_payload(pairing)

    response = client.post(_PATH, json=submit_payload)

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
    assert [call["stage"] for call in openai_client.responses.calls] == ["extraction"]
    assert openai_client.responses.calls[0]["store"] is False
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert re.search(r"fact-[0-9a-f]{12}", response.text) is None
    assert "claim-" not in response.text
    assert "Merged synthetic positioning" not in response.text

    replay = client.post(_PATH, json=submit_payload)
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")
    without_new_grant = client.post(
        _PATH,
        json={"handoff_stage": "begin", **_SYNTHETIC_REQUEST},
    )
    assert without_new_grant.status_code == 409
    assert without_new_grant.json()["errors"][0]["category"] == (
        "source_browser_handoff_not_eligible"
    )

    replacement = _selected_grant_and_begin(client)
    assert replacement["pairing_id"] != pairing["pairing_id"]
    assert events == ["igdb", "steam", "igdb", "igdb", "steam"]
    assert _SYNTHETIC_CAPSULE not in repr(coordinator.__dict__)
    assert _SYNTHETIC_CAPSULE not in repr(openai_client.responses.__dict__)


def test_browser_submit_accepts_lawful_about_slot_maximum() -> None:
    client, coordinator, openai_client, events = _selected_runtime(
        "g9b_about_lawful_max"
    )
    pairing = _selected_grant_and_begin(client)

    response = client.post(_PATH, json=_selected_submit_payload(pairing))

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
    assert [call["stage"] for call in openai_client.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert events == ["igdb", "steam", "igdb"]
    assert _SYNTHETIC_CAPSULE not in repr(coordinator.__dict__)
    assert _SYNTHETIC_CAPSULE not in repr(openai_client.responses.__dict__)


def test_feff_duplicate_candidate_rejects_before_source_or_report_publication() -> None:
    client, _coordinator, igdb, _steam, extractor, selector, events = _runtime()
    _grant(client)
    pairing = _begin(client)
    payload = _submit_payload(pairing)
    payload["page_html"] = _shared_capsule("rejected-feff-duplicate-canonical")

    response = client.post(_PATH, json=payload)

    assert response.status_code == 502
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["category"] == "source_structure_changed"
    assert "\ufeff" not in response.text
    assert "FEFF canonical" not in response.text
    assert events == ["provider_preflight", "igdb", "steam", "provider_preflight"]
    assert igdb.calls == [1942]
    assert extractor.calls == selector.calls == 0


@pytest.mark.parametrize(
    "case_id",
    [
        "rejected-about-missing-structural-marker",
        "rejected-about-duplicate-structural-marker",
        "rejected-about-content-heading-before-marker",
    ],
)
def test_browser_submit_consumes_pairing_on_about_heading_rejection(
    case_id: str,
) -> None:
    client, coordinator, igdb, _steam, extractor, selector, events = _runtime()
    _grant(client)
    pairing = _begin(client)
    payload = _submit_payload(pairing)
    capsule = _shared_capsule(case_id).replace("Synthetic Quest", "Hades")
    payload["page_html"] = capsule

    response = client.post(_PATH, json=payload)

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
    assert events == ["provider_preflight", "igdb", "steam", "provider_preflight"]
    assert igdb.calls == [1942]
    assert extractor.calls == selector.calls == 0
    assert "rendered_markdown" not in response.text
    assert "json_export" not in response.text
    assert capsule not in response.text
    assert capsule not in repr(coordinator.__dict__)

    replay = client.post(_PATH, json=payload)
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")
    new_begin = client.post(
        _PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    )
    assert new_begin.status_code == 409
    assert new_begin.json()["errors"][0]["category"] == (
        "source_browser_handoff_not_eligible"
    )


def test_begin_requires_grant_and_cancel_has_exact_zero_call_contract() -> None:
    client, _coordinator, igdb, steam, extractor, selector, events = _runtime()
    not_eligible = client.post(_PATH, json={"handoff_stage": "begin", **_REQUEST})
    assert not_eligible.status_code == 409
    assert not_eligible.json()["errors"][0]["category"] == (
        "source_browser_handoff_not_eligible"
    )

    _grant(client)
    pairing = _begin(client)
    before = list(events)
    cancel = client.post(
        _PATH,
        json={
            "handoff_stage": "cancel",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "cancel_reason": "user_cancelled",
        },
    )
    assert cancel.status_code == 200
    assert list(cancel.json()["data"]) == [
        "operation",
        "pairing_id",
        "cancelled",
        "cancel_reason",
    ]
    assert cancel.json()["data"]["cancelled"] is True
    assert events == before
    assert igdb.calls == [1942]
    assert steam.calls == [(1_145_360, "Hades")]
    assert extractor.calls == selector.calls == 0

    replay = client.post(
        _PATH,
        json={
            "handoff_stage": "cancel",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "cancel_reason": "user_cancelled",
        },
    )
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")


def test_explicit_age_assurance_declaration_consumes_pairing_then_returns_409() -> None:
    client, _coordinator, _igdb, _steam, _extractor, _selector, events = _runtime()
    _grant(client)
    pairing = _begin(client)
    before = list(events)
    response = client.post(
        _PATH,
        json={
            "handoff_stage": "cancel",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "cancel_reason": "source_age_assurance_unsupported",
        },
    )
    assert response.status_code == 409
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["category"] == (
        "source_age_assurance_unsupported"
    )
    assert events == before


def test_provider_preflight_failure_does_not_consume_pairing() -> None:
    client, coordinator, _igdb, _steam, _extractor, _selector, _events = _runtime(
        browser_preflight_error=True
    )
    _grant(client)
    pairing = _begin(client)
    payload = _submit_payload(pairing)
    response = client.post(_PATH, json=payload)
    assert response.status_code == 503
    assert response.json()["errors"][0]["category"] == "provider_configuration"
    submission = SteamBrowserSubmission(
        composite=SteamBrowserResearchComposite(
            igdb_id=1942,
            selected_title="Hades",
            steam_app_id=1_145_360,
            steam_expected_title="Hades",
            research_object_revision=9,
        ),
        pairing_id=pairing["pairing_id"],
        pairing_token=pairing["pairing_token"],
        bridge_nonce=pairing["bridge_nonce"],
        capture_protocol=CAPTURE_PROTOCOL,
        page_url=_FINAL_URL,
    )
    coordinator.validate_submission(submission)


@pytest.mark.parametrize(
    "content,headers,status,category",
    [
        (b"{}", {"Content-Type": "text/plain"}, 400, "input_validation"),
        (
            b"{}",
            {"Content-Type": "application/json", "Content-Encoding": "gzip"},
            400,
            "input_validation",
        ),
        (b"not-json", {"Content-Type": "application/json"}, 400, "input_validation"),
        (b"[]", {"Content-Type": "application/json"}, 400, "input_validation"),
        (
            b'{"handoff_stage":NaN}',
            {"Content-Type": "application/json"},
            400,
            "input_validation",
        ),
        (b"\xff", {"Content-Type": "application/json"}, 400, "input_validation"),
        (
            b"x" * 262_145,
            {"Content-Type": "application/json"},
            413,
            "source_response_too_large",
        ),
    ],
    ids=[
        "content-type",
        "content-encoding",
        "malformed-json",
        "non-object",
        "nan",
        "non-utf8",
        "body-too-large",
    ],
)
def test_route_rejects_unsafe_body_contract_without_input_echo(
    content: bytes,
    headers: dict[str, str],
    status: int,
    category: str,
) -> None:
    client, *_unused = _runtime()
    response = client.post(_PATH, content=content, headers=headers)
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["errors"][0]["category"] == category
    assert "page_html" not in response.text
    assert "pairing_token" not in response.text


def test_route_rejects_duplicate_keys_key_order_unknown_fields_and_query() -> None:
    client, *_unused = _runtime()
    invalid_bodies = (
        b'{"handoff_stage":"begin","handoff_stage":"begin"}',
        json.dumps({**_REQUEST, "handoff_stage": "begin"}).encode(),
        json.dumps({"handoff_stage": "begin", **_REQUEST, "extra": 1}).encode(),
    )
    for body in invalid_bodies:
        response = client.post(
            _PATH,
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 400
        assert response.json()["errors"][0]["category"] == "input_validation"
    query = client.post(
        _PATH + "?x=1",
        json={"handoff_stage": "begin", **_REQUEST},
    )
    assert query.status_code == 400
    assert query.json()["errors"][0]["category"] == "input_validation"
