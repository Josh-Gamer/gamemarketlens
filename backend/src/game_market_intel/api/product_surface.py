"""Closed startup surfaces for the local application factories."""

from typing import Literal, cast

ProductSurface = Literal["automatic_reports", "legacy_workbench"]

AUTOMATIC_REPORT_OPERATIONS = (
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

LEGACY_ONLY_OPERATIONS = (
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

LEGACY_WORKBENCH_OPERATIONS = AUTOMATIC_REPORT_OPERATIONS + LEGACY_ONLY_OPERATIONS

AUTOMATIC_REPORT_CAPABILITIES = (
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

LEGACY_WORKBENCH_CAPABILITIES = (
    "examples_catalogue",
    "example_run",
    "custom_preview",
    "custom_run",
    "steam_news_candidate_fetch",
    "game_identity_resolve",
    "wikidata_identity_resolve",
    "game_identity_match_resolve",
    "project_create",
    "project_list",
    "project_show",
    "project_decision_context_read",
    "project_delete",
    "research_report_example_catalogue",
    "research_report_example_run",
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


def validate_product_surface(value: object) -> ProductSurface:
    """Fail closed before settings or dependencies are constructed."""
    if type(value) is not str or value not in {"automatic_reports", "legacy_workbench"}:
        raise ValueError("Unsupported application surface.")
    return cast(ProductSurface, value)
