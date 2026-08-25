"""G12.5 end-to-end acceptance over real report, capture, and history owners."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from runpy import run_path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.research_reports.published_results import (
    EligibleAutomaticReportOperation,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.storage.errors import AutomaticReportHistoryNotFoundError
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryResultMetadataV2,
)

_HARNESS = Path(__file__).parents[1] / "acceptance_g11a_browser_app.py"
_HISTORY_PATH = "/api/research-reports/history"
_REGENERATION_RUN_PATH = "/api/research-reports/regeneration-intents/run"
_PROFILE_REGENERATION_PATH = (
    "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"
)
_FEEDBACK_REGENERATION_PATH = (
    "/api/research-reports/regeneration-intents/"
    "igdb-steam-store-player-feedback/user-page"
)
_PROFILE_PATH = "/api/research-reports/igdb-steam-store-profile"
_PROFILE_BROWSER_PATH = _PROFILE_PATH + "/user-page"
_FEEDBACK_PATH = "/api/research-reports/igdb-steam-store-player-feedback"
_FEEDBACK_BROWSER_PATH = _FEEDBACK_PATH + "/user-page"

_DIRECT_FAMILIES = {
    "igdb": "research_report_igdb_game_profile_run",
    "wikidata": "research_report_wikidata_game_profile_run",
    "combined": "research_report_igdb_wikidata_game_profile_run",
    "steam_profile": "research_report_igdb_steam_store_profile_run",
    "player_feedback": "research_report_igdb_steam_store_player_feedback_run",
}
_BROWSER_FAMILIES = {
    "browser_profile": "research_report_igdb_steam_store_browser_page_run",
    "browser_feedback": (
        "research_report_igdb_steam_store_player_feedback_browser_page_run"
    ),
}
_ALL_FAMILIES = (*_DIRECT_FAMILIES, *_BROWSER_FAMILIES)


def _load_harness(
    monkeypatch: MonkeyPatch,
    history_root: Path,
    *,
    combined_plan: str = "full",
    feedback_plan: str = "6",
) -> dict[str, Any]:
    monkeypatch.setenv("GMI_G12_5_ACCEPTANCE_MODE", "1")
    monkeypatch.setenv("GMI_G12_5_COMBINED_PLAN", combined_plan)
    monkeypatch.setenv("GMI_G12_5_FEEDBACK_PLAN", feedback_plan)
    monkeypatch.setenv("GMI_REPORT_HISTORY_ROOT", str(history_root))
    return run_path(str(_HARNESS))


def _request_for(state: dict[str, Any], family: str) -> dict[str, Any]:
    if family == "igdb":
        module = state["_igdb_report_test_module"]
        request = dict(cast(dict[str, Any], getattr(module, "_REQUEST")))
        request["selected_title"] = "Solo IGDB Beacon"
        return request
    if family == "wikidata":
        module = state["_wikidata_report_test_module"]
        return dict(cast(dict[str, Any], getattr(module, "_REQUEST")))
    if family == "combined":
        module = state["_g11c_report_test_module"]
        factory = cast(Callable[[], dict[str, Any]], getattr(module, "_request"))
        return factory()
    module = state["_steam_feedback_test_module"]
    request = dict(cast(dict[str, Any], getattr(module, "_REQUEST")))
    if family == "browser_profile":
        request["steam_app_id"] = 1_145_368
    elif family == "browser_feedback":
        request["steam_app_id"] = 1_145_369
    return request


def _direct_path(state: dict[str, Any], family: str) -> str:
    if family == "igdb":
        return cast(str, getattr(state["_igdb_report_test_module"], "_PATH"))
    if family == "wikidata":
        return cast(str, getattr(state["_wikidata_report_test_module"], "_PATH"))
    if family == "combined":
        return cast(str, getattr(state["_g11c_report_test_module"], "_PATH"))
    return _PROFILE_PATH if family == "steam_profile" else _FEEDBACK_PATH


def _capsule(request: dict[str, Any]) -> tuple[str, str]:
    steam_app_id = cast(int, request["steam_app_id"])
    title = cast(str, request["steam_expected_title"])
    page_url = f"https://store.steampowered.com/app/{steam_app_id}/synthetic_quest/"
    page_html = (
        '<!DOCTYPE html><html lang="en"><head>'
        f'<link rel="canonical" href="{page_url}">'
        f'<meta property="og:url" content="{page_url}">'
        f'</head><body><div class="apphub_AppName">{title}</div>'
        '<div class="game_description_snippet">Bounded synthetic short copy.</div>'
        '<div id="game_area_description"><h2>About This Game</h2>'
        "<p>Bounded synthetic product-page evidence.</p></div></body></html>"
    )
    return page_url, page_html


def _source_call_ledger(state: dict[str, Any]) -> tuple[int, ...]:
    return (
        cast(Any, state["_selected_igdb_report"]).attempts,
        cast(Any, state["_selected_wikidata_report"]).success_path_attempts,
        cast(Any, state["_selected_igdb_wikidata_report"]).attempts,
        len(cast(Any, state["_igdb_source"]).calls),
        len(cast(Any, state["_wikidata_source"]).calls),
        len(cast(list[str], state["_steam_events"])),
        len(cast(Any, state["_profile_igdb_source"]).calls),
        len(cast(list[str], state["_profile_events"])),
    )


def _ordinary_browser_parent(
    client: TestClient,
    family: str,
    request: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    direct_path = _PROFILE_PATH if family == "browser_profile" else _FEEDBACK_PATH
    browser_path = (
        _PROFILE_BROWSER_PATH if family == "browser_profile" else _FEEDBACK_BROWSER_PATH
    )
    grant = client.post(direct_path, json=request)
    assert grant.status_code == 409
    assert grant.json()["errors"][0]["category"] == "source_age_gate_required"
    begin = client.post(browser_path, json={"handoff_stage": "begin", **request})
    assert begin.status_code == 200
    pairing = cast(dict[str, Any], begin.json()["data"])
    page_url, page_html = _capsule(request)
    submit = client.post(
        browser_path,
        json={
            "handoff_stage": "submit",
            **request,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": pairing["capture_protocol"],
            "page_url": page_url,
            "page_html": page_html,
        },
    )
    assert submit.status_code == 200
    return cast(dict[str, Any], submit.json()["data"]), pairing


def _ordinary_parent(
    client: TestClient,
    state: dict[str, Any],
    family: str,
    request: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    if family in _BROWSER_FAMILIES:
        return _ordinary_browser_parent(client, family, request)
    response = client.post(_direct_path(state, family), json=request)
    assert response.status_code == 200
    return cast(dict[str, Any], response.json()["data"]), None


def _create_intent(client: TestClient, parent_report_id: str) -> dict[str, Any]:
    response = client.post(f"{_HISTORY_PATH}/{parent_report_id}/regeneration-intents")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["warnings"] == []
    return cast(dict[str, Any], response.json()["data"])


def _browser_regeneration(
    client: TestClient,
    family: str,
    intent: dict[str, Any],
    ordinary_pairing: dict[str, Any] | None,
) -> dict[str, Any]:
    path = (
        _PROFILE_REGENERATION_PATH
        if family == "browser_profile"
        else _FEEDBACK_REGENERATION_PATH
    )
    begin = client.post(
        path,
        json={
            "handoff_stage": "begin",
            "regeneration_intent_id": intent["regeneration_intent_id"],
        },
    )
    assert begin.status_code == 200
    pairing = cast(dict[str, Any], begin.json()["data"])
    assert ordinary_pairing is not None
    assert pairing["pairing_id"] != ordinary_pairing["pairing_id"]
    assert pairing["pairing_token"] != ordinary_pairing["pairing_token"]
    assert pairing["bridge_nonce"] != ordinary_pairing["bridge_nonce"]
    request = cast(dict[str, Any], pairing["research_object"])
    page_url, page_html = _capsule(request)
    response = client.post(
        path,
        json={
            "handoff_stage": "submit",
            **request,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": pairing["capture_protocol"],
            "page_url": page_url,
            "page_html": page_html,
        },
    )
    assert response.status_code == 200
    replay = client.post(
        path,
        json={
            "handoff_stage": "submit",
            **request,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": pairing["capture_protocol"],
            "page_url": page_url,
            "page_html": page_html,
        },
    )
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == ("source_browser_handoff_replayed")
    return cast(dict[str, Any], response.json()["data"])


def _direct_regeneration(client: TestClient, intent: dict[str, Any]) -> dict[str, Any]:
    response = client.post(
        _REGENERATION_RUN_PATH,
        json={"regeneration_intent_id": intent["regeneration_intent_id"]},
    )
    assert response.status_code == 200
    replay = client.post(
        _REGENERATION_RUN_PATH,
        json={"regeneration_intent_id": intent["regeneration_intent_id"]},
    )
    assert replay.status_code == 409
    assert replay.json()["errors"][0]["category"] == (
        "research_report_regeneration_intent_replayed"
    )
    return cast(dict[str, Any], response.json()["data"])


def _current_report_id(data: dict[str, Any]) -> str:
    return cast(str, cast(dict[str, Any], data["run_metadata"])["report_id"])


def _current_generated_at(data: dict[str, Any]) -> str:
    return cast(str, cast(dict[str, Any], data["run_metadata"])["generated_at"])


def _canonical_json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    ).encode("utf-8")


def _assert_current_saved_parity(
    client: TestClient,
    history: AutomaticReportHistoryService,
    current: dict[str, Any],
) -> None:
    report_id = _current_report_id(current)
    stored = history.read(report_id)
    reopened_response = client.get(f"{_HISTORY_PATH}/{report_id}")
    assert reopened_response.status_code == 200
    reopened = cast(dict[str, Any], reopened_response.json()["data"])
    assert stored.report_markdown_bytes == cast(
        str, current["rendered_markdown"]
    ).encode("utf-8")
    assert stored.report_json_bytes == _canonical_json_bytes(current["json_export"])
    assert reopened["rendered_markdown"] == current["rendered_markdown"]
    assert reopened["json_export"] == current["json_export"]


@pytest.mark.parametrize("family", _ALL_FAMILIES)
def test_all_seven_families_capture_parent_and_regenerate_saved_child_end_to_end(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    family: str,
) -> None:
    history_root = tmp_path / family
    state = _load_harness(monkeypatch, history_root)
    history = AutomaticReportHistoryService(history_root)
    request = _request_for(state, family)
    operation = cast(
        EligibleAutomaticReportOperation,
        (_DIRECT_FAMILIES | _BROWSER_FAMILIES)[family],
    )

    with TestClient(cast(FastAPI, state["app"])) as client:
        parent, ordinary_pairing = _ordinary_parent(client, state, family, request)
        assert parent["operation"] == operation
        assert parent["history_capture"] == "saved"
        parent_report_id = _current_report_id(parent)
        parent_generated_at = _current_generated_at(parent)
        parent_detail_before = history.read(parent_report_id)
        parent_context = history.read_regeneration_context(parent_report_id)
        assert parent_context.report.generation_number == 0

        before_intent = _source_call_ledger(state)
        intent = _create_intent(client, parent_report_id)
        assert _source_call_ledger(state) == before_intent
        assert intent["parent_report_id"] == parent_report_id
        assert intent["generation_operation"] == operation
        expected_kind = "browser_assisted" if family in _BROWSER_FAMILIES else "direct"
        assert intent["execution_kind"] == expected_kind

        current = (
            _browser_regeneration(client, family, intent, ordinary_pairing)
            if family in _BROWSER_FAMILIES
            else _direct_regeneration(client, intent)
        )
        assert _source_call_ledger(state) != before_intent
        assert current["operation"] == operation
        assert current["history_capture"] == "saved"
        child_report_id = _current_report_id(current)
        assert child_report_id != parent_report_id
        assert _current_generated_at(current) != parent_generated_at

        child_detail = history.read(child_report_id)
        child_metadata = child_detail.result_metadata
        assert isinstance(child_metadata, AutomaticReportHistoryResultMetadataV2)
        assert child_metadata.metadata_version == 2
        assert child_metadata.lineage.lineage_version == 2
        assert child_metadata.lineage.refinement_kind == "rerun_same_scope"
        assert child_metadata.lineage.parent_report_id == parent_report_id
        assert child_metadata.lineage.root_report_id == parent_report_id
        assert child_metadata.lineage.generation_number == 1
        assert child_metadata.lineage.parent_snapshot is not None
        assert child_metadata.lineage.parent_snapshot.report_id == parent_report_id
        assert child_metadata.lineage.parent_snapshot.generation_number == 0
        child_context = history.read_regeneration_context(child_report_id)
        assert child_context.regeneration_descriptor == (
            parent_context.regeneration_descriptor
        )
        assert child_context.scope_sha256 == parent_context.scope_sha256

        _assert_current_saved_parity(client, history, current)
        parent_detail_after = history.read(parent_report_id)
        assert parent_detail_after.report_markdown_bytes == (
            parent_detail_before.report_markdown_bytes
        )
        assert (
            parent_detail_after.report_json_bytes
            == parent_detail_before.report_json_bytes
        )
        assert (
            parent_detail_after.result_metadata == parent_detail_before.result_metadata
        )

        routes = {
            (route.path, method)
            for route in cast(FastAPI, client.app).routes
            if isinstance(route, APIRoute) and route.path.startswith("/api/")
            for method in (route.methods or set())
            if method in {"GET", "POST", "DELETE"}
        }
        assert len(routes) == 30
        assert len(client.get("/api/health").json()["data"]["capabilities"]) == 30


def test_combined_full_partial_chain_keeps_same_scope_and_survives_ancestor_delete(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    history_root = tmp_path / "combined-variability"
    state = _load_harness(
        monkeypatch,
        history_root,
        combined_plan="full,igdb_partial,wikidata_partial",
    )
    history = AutomaticReportHistoryService(history_root)
    request = _request_for(state, "combined")

    with TestClient(cast(FastAPI, state["app"])) as client:
        root, _pairing = _ordinary_parent(client, state, "combined", request)
        root_id = _current_report_id(root)
        first = _direct_regeneration(client, _create_intent(client, root_id))
        first_id = _current_report_id(first)
        second = _direct_regeneration(client, _create_intent(client, first_id))
        second_id = _current_report_id(second)

        reports = (root, first, second)
        assert tuple(
            cast(dict[str, Any], item["json_export"])["source_coverage"][
                "publication_mode"
            ]
            for item in reports
        ) == ("combined", "igdb_partial", "wikidata_partial")
        assert tuple(
            cast(dict[str, Any], item["json_export"])["source_coverage"][
                "collected_source_count"
            ]
            for item in reports
        ) == (2, 1, 1)
        assert len({root_id, first_id, second_id}) == 3

        contexts = tuple(
            history.read_regeneration_context(report_id)
            for report_id in (root_id, first_id, second_id)
        )
        assert (
            contexts[0].regeneration_descriptor == contexts[1].regeneration_descriptor
        )
        assert (
            contexts[1].regeneration_descriptor == contexts[2].regeneration_descriptor
        )
        assert contexts[0].scope_sha256 == contexts[1].scope_sha256
        assert contexts[1].scope_sha256 == contexts[2].scope_sha256
        grandchild = history.read(second_id)
        metadata = cast(
            AutomaticReportHistoryResultMetadataV2, grandchild.result_metadata
        )
        assert metadata.lineage.generation_number == 2
        assert metadata.lineage.parent_report_id == first_id
        assert metadata.lineage.root_report_id == root_id
        assert metadata.lineage.parent_snapshot is not None
        assert metadata.lineage.parent_snapshot.report_id == first_id
        assert metadata.lineage.parent_snapshot.generation_number == 1
        _assert_current_saved_parity(client, history, second)

        assert client.delete(f"{_HISTORY_PATH}/{root_id}").status_code == 200
        assert client.delete(f"{_HISTORY_PATH}/{first_id}").status_code == 200
        assert client.get(f"{_HISTORY_PATH}/{second_id}").status_code == 200
        _assert_current_saved_parity(client, history, second)


def test_direct_player_feedback_fresh_runs_publish_exact_six_four_two_matrix(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    history_root = tmp_path / "feedback-variability"
    state = _load_harness(
        monkeypatch,
        history_root,
        feedback_plan="6,4,2",
    )
    history = AutomaticReportHistoryService(history_root)
    request = _request_for(state, "player_feedback")
    events = cast(list[str], state["_steam_events"])
    start = len(events)

    with TestClient(cast(FastAPI, state["app"])) as client:
        root, _pairing = _ordinary_parent(client, state, "player_feedback", request)
        root_id = _current_report_id(root)
        first_intent = _create_intent(client, root_id)
        assert "warning" not in json.dumps(first_intent).lower()
        first = _direct_regeneration(client, first_intent)
        first_id = _current_report_id(first)
        second_intent = _create_intent(client, first_id)
        assert "warning" not in json.dumps(second_intent).lower()
        second = _direct_regeneration(client, second_intent)

        reports = (root, first, second)
        assert tuple(
            cast(dict[str, Any], item["coverage"])["source_count"] for item in reports
        ) == (6, 4, 2)
        assert tuple(
            tuple(
                pair["status"]
                for pair in cast(dict[str, Any], item["coverage"])["player_feedback"][
                    "language_pairs"
                ]
            )
            for item in reports
        ) == (
            ("collected", "collected"),
            ("collected", "source_unavailable"),
            ("source_unavailable", "source_unavailable"),
        )
        review_events = [
            event for event in events[start:] if event.startswith("review:")
        ]
        one_run = [
            "review:english:positive",
            "review:english:negative",
            "review:schinese:positive",
            "review:schinese:negative",
        ]
        assert review_events == one_run * 3

        contexts = tuple(
            history.read_regeneration_context(_current_report_id(item))
            for item in reports
        )
        assert (
            contexts[0].regeneration_descriptor == contexts[1].regeneration_descriptor
        )
        assert (
            contexts[1].regeneration_descriptor == contexts[2].regeneration_descriptor
        )
        assert contexts[0].scope_sha256 == contexts[1].scope_sha256
        assert contexts[1].scope_sha256 == contexts[2].scope_sha256
        serialized = json.dumps(reports, ensure_ascii=False).lower()
        assert "76561198000000000" not in serialized
        assert "private-fake" not in serialized
        assert "recommendationid" not in serialized
        assert "page_html" not in serialized
        _assert_current_saved_parity(client, history, second)


def test_latest_five_can_evict_parent_without_orphaning_committed_child(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    history_root = tmp_path / "latest-five"
    state = _load_harness(monkeypatch, history_root)
    history = AutomaticReportHistoryService(history_root)
    request = _request_for(state, "igdb")

    with TestClient(cast(FastAPI, state["app"])) as client:
        parent, _pairing = _ordinary_parent(client, state, "igdb", request)
        parent_id = _current_report_id(parent)
        support = run_path(
            str(Path(__file__).parents[1] / "unit" / "report_history_test_support.py")
        )
        make_request = cast(Callable[[str], Any], support["make_request"])
        for ordinal in range(4):
            history.save(make_request(f"report-{ordinal + 1:012x}"))
        assert len(history.list().reports) == 5

        current = _direct_regeneration(client, _create_intent(client, parent_id))
        child_id = _current_report_id(current)
        assert len(history.list().reports) == 5
        assert all(item.report_id != parent_id for item in history.list().reports)
        with pytest.raises(AutomaticReportHistoryNotFoundError):
            history.read(parent_id)
        _assert_current_saved_parity(client, history, current)
        assert client.delete(f"{_HISTORY_PATH}/{child_id}").status_code == 200


def test_parent_and_child_delete_independently_without_cascade(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    first_root = tmp_path / "delete-parent"
    first_state = _load_harness(monkeypatch, first_root)
    first_history = AutomaticReportHistoryService(first_root)
    with TestClient(cast(FastAPI, first_state["app"])) as client:
        parent, _pairing = _ordinary_parent(
            client, first_state, "igdb", _request_for(first_state, "igdb")
        )
        parent_id = _current_report_id(parent)
        child = _direct_regeneration(client, _create_intent(client, parent_id))
        child_id = _current_report_id(child)
        assert client.delete(f"{_HISTORY_PATH}/{parent_id}").status_code == 200
        _assert_current_saved_parity(client, first_history, child)
        assert client.delete(f"{_HISTORY_PATH}/{child_id}").status_code == 200

    second_root = tmp_path / "delete-child"
    second_state = _load_harness(monkeypatch, second_root)
    second_history = AutomaticReportHistoryService(second_root)
    with TestClient(cast(FastAPI, second_state["app"])) as client:
        parent, _pairing = _ordinary_parent(
            client, second_state, "igdb", _request_for(second_state, "igdb")
        )
        parent_id = _current_report_id(parent)
        child = _direct_regeneration(client, _create_intent(client, parent_id))
        child_id = _current_report_id(child)
        assert client.delete(f"{_HISTORY_PATH}/{child_id}").status_code == 200
        assert second_history.read(parent_id).report.report_id == parent_id
