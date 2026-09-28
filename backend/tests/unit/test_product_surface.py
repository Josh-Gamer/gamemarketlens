"""The finite startup contract is independent of request or settings input."""

import inspect

import pytest

from game_market_intel.api.app import create_app
from game_market_intel.api.local_data_app import (
    LOCAL_DATA_CAPABILITIES,
    LOCAL_DATA_OPERATIONS,
)
from game_market_intel.api.product_surface import (
    AUTOMATIC_REPORT_CAPABILITIES,
    AUTOMATIC_REPORT_OPERATIONS,
    validate_product_surface,
)

EXPECTED_REPORT_OPERATIONS = (
    (
        "GET",
        "/api/health",
    ),
    (
        "POST",
        "/api/game-identities/matches/resolve",
    ),
    (
        "POST",
        "/api/research-reports/igdb-game-profile",
    ),
    (
        "POST",
        "/api/research-reports/wikidata-game-profile",
    ),
    (
        "POST",
        "/api/research-reports/igdb-wikidata-game-profile",
    ),
    (
        "POST",
        "/api/research-reports/igdb-steam-store-profile",
    ),
    (
        "POST",
        "/api/research-reports/igdb-steam-store-profile/user-page",
    ),
    (
        "POST",
        "/api/research-reports/igdb-steam-store-player-feedback",
    ),
    (
        "POST",
        "/api/research-reports/igdb-steam-store-player-feedback/user-page",
    ),
    (
        "GET",
        "/api/research-reports/history",
    ),
    (
        "GET",
        "/api/research-reports/history/{report_id}",
    ),
    (
        "DELETE",
        "/api/research-reports/history/{report_id}",
    ),
    (
        "POST",
        "/api/research-reports/history/{report_id}/regeneration-intents",
    ),
    (
        "POST",
        "/api/research-reports/regeneration-intents/run",
    ),
    (
        "POST",
        "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
    ),
    (
        "POST",
        "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
    ),
)

EXPECTED_RETIRED_OPERATIONS = (
    (
        "GET",
        "/api/examples",
    ),
    (
        "POST",
        "/api/examples/{example_id}/run",
    ),
    (
        "POST",
        "/api/custom/preview",
    ),
    (
        "POST",
        "/api/custom/run",
    ),
    (
        "POST",
        "/api/source-candidates/steam-news/fetch",
    ),
    (
        "POST",
        "/api/game-identities/resolve",
    ),
    (
        "POST",
        "/api/game-identities/wikidata/resolve",
    ),
    (
        "POST",
        "/api/projects",
    ),
    (
        "GET",
        "/api/projects",
    ),
    (
        "GET",
        "/api/projects/{project_id}",
    ),
    (
        "GET",
        "/api/projects/{project_id}/runs/{run_id}/decision-context",
    ),
    (
        "DELETE",
        "/api/projects/{project_id}",
    ),
    (
        "GET",
        "/api/research-report-examples",
    ),
    (
        "POST",
        "/api/research-report-examples/{example_id}/run",
    ),
)

EXPECTED_REPORT_CAPABILITIES = (
    "game_identity_match_resolve",
    "research_report_igdb_game_profile_run",
    "research_report_wikidata_game_profile_run",
    "research_report_igdb_wikidata_game_profile_run",
    "research_report_igdb_steam_store_profile_run",
    "research_report_igdb_steam_store_browser_page_handoff",
    "research_report_igdb_steam_store_player_feedback_run",
    "research_report_igdb_steam_store_player_feedback_browser_page_handoff",
    "research_report_history_capture",
    "research_report_history_list",
    "research_report_history_read",
    "research_report_history_delete",
    "research_report_regeneration_intent_create",
    "research_report_regeneration_direct_run",
    "research_report_regeneration_steam_store_browser_rehandoff",
    "research_report_regeneration_player_feedback_browser_rehandoff",
)


def test_exact_finite_inventories_and_order() -> None:
    assert AUTOMATIC_REPORT_OPERATIONS == EXPECTED_REPORT_OPERATIONS
    assert set(AUTOMATIC_REPORT_OPERATIONS).isdisjoint(EXPECTED_RETIRED_OPERATIONS)
    assert AUTOMATIC_REPORT_CAPABILITIES == EXPECTED_REPORT_CAPABILITIES
    assert len(set(AUTOMATIC_REPORT_OPERATIONS)) == 16
    assert LOCAL_DATA_OPERATIONS == (
        ("GET", "/api/health"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
        ("DELETE", "/api/projects/{project_id}"),
    )
    assert LOCAL_DATA_CAPABILITIES == (
        "project_list",
        "project_show",
        "project_decision_context_read",
        "project_delete",
    )
    parameter = inspect.signature(create_app).parameters["surface"]
    assert parameter.kind == inspect.Parameter.KEYWORD_ONLY
    assert parameter.default == "automatic_reports"


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "unknown",
        "AUTOMATIC_REPORTS",
        "legacy_workbench",
        1,
        False,
        [],
        {},
        b"legacy_workbench",
    ],
)
def test_invalid_surface_fails_closed(value: object) -> None:
    with pytest.raises(ValueError, match="^Unsupported application surface[.]$"):
        validate_product_surface(value)


@pytest.mark.parametrize("surface", ["automatic_reports"])
def test_only_exact_strings_are_accepted(surface: str) -> None:
    assert validate_product_surface(surface) == surface

    class DisguisedSurface(str):
        pass

    with pytest.raises(ValueError):
        validate_product_surface(DisguisedSurface(surface))
