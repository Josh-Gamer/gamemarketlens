"""G10B discriminants over the unchanged strict browser capsule protocol."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.igdb_steam_player_feedback_report import (
    selected_igdb_steam_player_feedback_run_data,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportResult,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserPairingIssue,
    SteamBrowserSubmission,
)

IGDB_STEAM_PLAYER_FEEDBACK_USER_PAGE_PATH = (
    "/api/research-reports/igdb-steam-store-player-feedback/user-page"
)


def player_feedback_browser_pairing_data(
    issue: SteamBrowserPairingIssue,
) -> dict[str, Any]:
    return {
        "operation": (
            "research_report_igdb_steam_store_player_feedback_browser_page_pairing"
        ),
        "pairing_id": issue.pairing_id,
        "pairing_token": issue.pairing_token,
        "bridge_nonce": issue.bridge_nonce,
        "expires_at": issue.expires_at.isoformat().replace("+00:00", "Z"),
        "capture_protocol": CAPTURE_PROTOCOL,
        "research_object": issue.composite.ordered_dict(),
    }


def player_feedback_browser_cancel_data(
    request: SteamBrowserHandoffCancelRequest,
) -> dict[str, Any]:
    return {
        "operation": (
            "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel"
        ),
        "pairing_id": request.pairing_id,
        "cancelled": True,
        "cancel_reason": request.cancel_reason,
    }


def player_feedback_browser_report_run_data(
    submission: SteamBrowserSubmission,
    result: SelectedIgdbSteamPlayerFeedbackResearchReportResult,
) -> dict[str, Any]:
    composite = submission.composite
    request = SelectedIgdbSteamResearchReportRequest(
        igdb_id=composite.igdb_id,
        selected_title=composite.selected_title,
        steam_app_id=composite.steam_app_id,
        steam_expected_title=composite.steam_expected_title,
        research_object_revision=composite.research_object_revision,
    )
    base = selected_igdb_steam_player_feedback_run_data(
        request,
        result,
        operation=("research_report_igdb_steam_store_player_feedback_browser_page_run"),
    )
    return {
        "operation": base["operation"],
        "research_sources": base["research_sources"],
        "coverage": base["coverage"],
        "source_handoff": {
            "method": "webextension_active_tab",
            "capture_protocol": "steam_store_browser_parser_capsule_v1",
            "explicit_user_action": "send_current_steam_page",
            "user_completion_attestation": "manual_provider_access_outside_gmi",
            "backend_fetched_accepted_page": False,
            "challenge_automation_performed": False,
            "cookie_or_account_state_imported": False,
            "raw_capture_retained": False,
        },
        "rendered_markdown": base["rendered_markdown"],
        "json_export": base["json_export"],
        "run_metadata": base["run_metadata"],
    }
