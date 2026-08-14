"""Regression contract for collection-early provider and network isolation."""

# ruff: noqa: E402 -- the environment canary must run before production imports.

import os

PROVIDER_ENV_NAMES = (
    "GMI_PROVIDER",
    "OPENAI_MODEL",
    "GMI_RESEARCH_REPORT_PROVIDER",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_ID",
    "GMI_IGDB_CLIENT_SECRET",
)
COLLECTION_ENV_ABSENT = {
    name: os.environ.get(name) is None for name in PROVIDER_ENV_NAMES
}

import importlib
import json
import socket
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import openai
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from game_market_intel.config import AppSettings
from game_market_intel.examples import (
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.llm import factory as analysis_provider_factory
from game_market_intel.research_reports.providers import (
    factory as research_provider_factory,
)
from game_market_intel.services.research_reports import run_research_report_example

api_app = importlib.import_module("game_market_intel.api.app")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = BACKEND_ROOT.parent
ROOT = BACKEND_ROOT
NETWORK_BLOCK_MESSAGE = "Outbound network is disabled during pytest."
OPENAI_BLOCK_MESSAGE = "Real OpenAI client construction is disabled during pytest."
HOSTILE_SYNTHETIC_ENV = {
    "GMI_PROVIDER": "openai",
    "OPENAI_MODEL": "synthetic-analysis-model",
    "GMI_RESEARCH_REPORT_PROVIDER": "openai",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL": "synthetic-report-model",
    "OPENAI_API_KEY": "synthetic-not-a-secret",
    "GMI_IGDB_CLIENT_ID": "synthetic-client",
    "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
}


def _offline_settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )


def _set_hostile_synthetic_environment(monkeypatch: MonkeyPatch) -> None:
    for name, value in HOSTILE_SYNTHETIC_ENV.items():
        monkeypatch.setenv(name, value)


def _install_fail_on_openai_construction(
    monkeypatch: MonkeyPatch,
) -> dict[str, int]:
    calls = {"openai": 0}

    def fail_openai(**_kwargs: object) -> None:
        calls["openai"] += 1
        raise AssertionError("A real OpenAI constructor was reached.")

    monkeypatch.setattr(research_provider_factory, "OpenAI", fail_openai)
    monkeypatch.setattr(analysis_provider_factory, "OpenAI", fail_openai)
    return calls


def test_provider_environment_is_absent_before_collection_and_test_execution() -> None:
    assert COLLECTION_ENV_ABSENT == {name: True for name in PROVIDER_ENV_NAMES}
    assert all(os.environ.get(name) is None for name in PROVIDER_ENV_NAMES)


def test_test_local_synthetic_environment_is_scoped(
    monkeypatch: MonkeyPatch,
) -> None:
    assert all(os.environ.get(name) is None for name in PROVIDER_ENV_NAMES)
    with monkeypatch.context() as scoped:
        for name, value in HOSTILE_SYNTHETIC_ENV.items():
            scoped.setenv(name, value)
        assert {
            name: os.environ.get(name) for name in PROVIDER_ENV_NAMES
        } == HOSTILE_SYNTHETIC_ENV
    assert all(os.environ.get(name) is None for name in PROVIDER_ENV_NAMES)


def test_fixture_report_ignores_hostile_test_local_environment(
    monkeypatch: MonkeyPatch,
) -> None:
    _set_hostile_synthetic_environment(monkeypatch)
    constructor_calls = _install_fail_on_openai_construction(monkeypatch)
    transport_calls = {"igdb": 0}

    def fail_igdb_transport() -> None:
        transport_calls["igdb"] += 1
        raise AssertionError("A real Twitch/IGDB transport was constructed.")

    monkeypatch.setattr(api_app, "HttpxIgdbIdentityTransport", fail_igdb_transport)
    result = run_research_report_example(
        "synthetic-foundation",
        settings=_offline_settings(),
        clock=lambda: datetime(2026, 8, 1, 0, 0, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )

    expected = (
        REPOSITORY_ROOT / "docs" / "sample_automatic_research_report.md"
    ).read_text(encoding="utf-8")
    assert result.markdown == expected
    assert result.report.provider_metadata.provider == "mock"
    assert result.report.provider_metadata.provider_call_count == 0
    assert constructor_calls == {"openai": 0}
    assert transport_calls == {"igdb": 0}


def test_checked_in_api_owns_offline_settings_under_hostile_environment(
    monkeypatch: MonkeyPatch,
) -> None:
    _set_hostile_synthetic_environment(monkeypatch)
    constructor_calls = _install_fail_on_openai_construction(monkeypatch)
    transport_calls = {"igdb": 0}
    runner_calls: list[str] = []

    def fail_igdb_transport() -> None:
        transport_calls["igdb"] += 1
        raise AssertionError("A real Twitch/IGDB transport was constructed.")

    def runner(example_id: str) -> Any:
        runner_calls.append(example_id)
        return run_research_report_example(
            example_id,
            settings=_offline_settings(),
            clock=lambda: datetime(2026, 8, 1, 0, 0, tzinfo=UTC),
            report_id_factory=lambda: "report-0123456789ab",
        )

    monkeypatch.setattr(api_app, "HttpxIgdbIdentityTransport", fail_igdb_transport)
    ignored_service = cast(Any, object())
    backend = api_app.create_app(
        settings=_offline_settings(),
        identity_service=ignored_service,
        wikidata_identity_service=ignored_service,
        research_report_runner=runner,
        selected_igdb_report_service=ignored_service,
        selected_igdb_steam_report_service=ignored_service,
        steam_browser_handoff_coordinator=ignored_service,
        selected_igdb_steam_browser_report_service=ignored_service,
    )
    client = TestClient(backend)

    catalogue = client.get("/api/research-report-examples")
    response = client.post("/api/research-report-examples/synthetic-foundation/run")
    operations = {
        (method, route.path)
        for route in backend.routes
        if isinstance(route, APIRoute)
        for method in (route.methods or ())
    }

    assert catalogue.status_code == 200
    assert response.status_code == 200
    assert (
        response.json()["data"]["json_export"]["provider_metadata"]["provider"]
        == "mock"
    )
    assert response.json()["data"]["rendered_markdown"] == (
        REPOSITORY_ROOT / "docs" / "sample_automatic_research_report.md"
    ).read_text(encoding="utf-8")
    assert len(operations) == 23
    assert ("POST", "/api/game-identities/matches/resolve") in operations
    assert ("POST", "/api/research-reports/igdb-game-profile") in operations
    assert ("POST", "/api/research-reports/wikidata-game-profile") in operations
    assert (
        "POST",
        "/api/research-reports/igdb-wikidata-game-profile",
    ) in operations
    assert ("POST", "/api/research-reports/igdb-steam-store-profile") in operations
    assert (
        "POST",
        "/api/research-reports/igdb-steam-store-profile/user-page",
    ) in operations
    assert (
        "POST",
        "/api/research-reports/igdb-steam-store-player-feedback",
    ) in operations
    assert (
        "POST",
        "/api/research-reports/igdb-steam-store-player-feedback/user-page",
    ) in operations
    assert runner_calls == ["synthetic-foundation"]
    assert constructor_calls == {"openai": 0}
    assert transport_calls == {"igdb": 0}


def test_selected_report_language_validation_has_one_shared_authority() -> None:
    identity_models = (
        ROOT / "src" / "game_market_intel" / "identity" / "models.py"
    ).read_text(encoding="utf-8")
    selected_services = (
        ROOT
        / "src"
        / "game_market_intel"
        / "services"
        / "selected_wikidata_research_report.py",
        ROOT
        / "src"
        / "game_market_intel"
        / "services"
        / "selected_igdb_wikidata_research_report.py",
    )

    assert identity_models.count("def validate_canonical_language_tag(") == 1
    assert "canonical = normalize_language_tag(value)" in identity_models
    for path in selected_services:
        source = path.read_text(encoding="utf-8")
        assert source.count("validate_canonical_language_tag") == 2
        assert source.count("return validate_canonical_language_tag(value)") == 1
        assert "_LANGUAGE =" not in source
        assert "value.lower()" not in source


def test_current_analysis_mock_is_immune_to_hostile_environment(
    monkeypatch: MonkeyPatch,
) -> None:
    _set_hostile_synthetic_environment(monkeypatch)
    constructor_calls = _install_fail_on_openai_construction(monkeypatch)

    result = run_example_pack_analysis(
        get_example_pack_by_cli_id("hades"),
        settings=_offline_settings(),
    )
    payload = json.loads(result.json_export)

    assert payload["schema_version"] == "3c.3"
    assert payload["provider_metadata"]["provider"] == "mock"
    assert constructor_calls == {"openai": 0}


def _socket_connect() -> None:
    with socket.socket() as connection:
        connection.connect(("192.0.2.1", 443))


def _socket_connect_ex() -> object:
    with socket.socket() as connection:
        return connection.connect_ex(("192.0.2.1", 443))


def _socket_sendto() -> object:
    with socket.socket(type=socket.SOCK_DGRAM) as connection:
        return connection.sendto(b"guard-probe", ("192.0.2.1", 443))


@pytest.mark.parametrize(
    "attempt",
    (
        lambda: socket.getaddrinfo("guard-target.invalid", 443),
        lambda: socket.create_connection(("192.0.2.1", 443)),
        _socket_connect,
        _socket_connect_ex,
        _socket_sendto,
    ),
)
def test_network_guard_fails_before_outbound_activity(
    attempt: Callable[[], object],
) -> None:
    with pytest.raises(AssertionError) as error:
        attempt()

    assert str(error.value) == NETWORK_BLOCK_MESSAGE
    assert "guard-target" not in str(error.value)
    assert "192.0.2.1" not in str(error.value)


@pytest.mark.parametrize("constructor", (openai.OpenAI, openai.AsyncOpenAI))
def test_real_openai_construction_is_blocked(
    constructor: Callable[..., object],
) -> None:
    with pytest.raises(AssertionError) as error:
        constructor(api_key="synthetic-not-a-secret")

    assert str(error.value) == OPENAI_BLOCK_MESSAGE
    assert "synthetic-not-a-secret" not in str(error.value)
