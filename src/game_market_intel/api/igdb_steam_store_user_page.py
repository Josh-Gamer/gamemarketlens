"""Strict JSON route contract for Steam browser-page handoff."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Request
from pydantic import ValidationError

from game_market_intel.api.igdb_steam_store_report import (
    selected_igdb_steam_research_report_run_data,
)
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportResult,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportResult,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffRequest,
    SteamBrowserPairingIssue,
    SteamBrowserSubmission,
)

IGDB_STEAM_STORE_USER_PAGE_PATH = (
    "/api/research-reports/igdb-steam-store-profile/user-page"
)
MAX_USER_PAGE_REQUEST_BYTES = 262_144

_BEGIN_KEYS = (
    "handoff_stage",
    "igdb_id",
    "selected_title",
    "steam_app_id",
    "steam_expected_title",
    "research_object_revision",
)
_SUBMIT_KEYS = (
    *_BEGIN_KEYS,
    "pairing_id",
    "pairing_token",
    "bridge_nonce",
    "capture_method",
    "capture_protocol",
    "page_url",
    "page_html",
)
_CANCEL_KEYS = (
    *_BEGIN_KEYS,
    "pairing_id",
    "pairing_token",
    "bridge_nonce",
    "cancel_reason",
)


@dataclass(frozen=True)
class SteamBrowserHandoffApiError(ValueError):
    category: Literal["input_validation", "source_response_too_large"]
    message: str
    status_code: int


class _DuplicateKeyError(ValueError):
    pass


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    projected: dict[str, Any] = {}
    for key, value in pairs:
        if key in projected:
            raise _DuplicateKeyError
        projected[key] = value
    return projected


def _reject_constant(_value: str) -> None:
    raise ValueError


async def parse_steam_browser_handoff_request(
    request: Request,
) -> SteamBrowserHandoffRequest:
    """Stream and validate one exact ordered JSON object without public input detail."""

    if request.query_params:
        raise _input_error("Query parameters are not allowed for this operation.")
    content_types = request.headers.getlist("content-type")
    if (
        len(content_types) != 1
        or content_types[0].strip().lower() != "application/json"
    ):
        raise _input_error("This operation accepts application/json only.")
    encodings = request.headers.getlist("content-encoding")
    if len(encodings) > 1 or (encodings and encodings[0].strip().lower() != "identity"):
        raise _input_error("This operation accepts only identity content encoding.")
    lengths = request.headers.getlist("content-length")
    if len(lengths) > 1:
        raise _input_error("The request Content-Length contract is invalid.")
    if lengths:
        try:
            declared = int(lengths[0], 10)
        except ValueError:
            raise _input_error(
                "The request Content-Length contract is invalid."
            ) from None
        if declared < 0:
            raise _input_error("The request Content-Length contract is invalid.")
        if declared > MAX_USER_PAGE_REQUEST_BYTES:
            raise _too_large()
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_USER_PAGE_REQUEST_BYTES:
            del body
            raise _too_large()
    try:
        text = bytes(body).decode("utf-8", "strict")
    except UnicodeDecodeError:
        del body
        raise _input_error("The request body must be strict UTF-8 JSON.") from None
    del body
    try:
        value = json.loads(
            text,
            object_pairs_hook=_object_pairs,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, _DuplicateKeyError, ValueError, TypeError):
        del text
        raise _input_error("The request body must be one strict JSON object.") from None
    del text
    if not isinstance(value, dict):
        del value
        raise _input_error("The request body must be one strict JSON object.")
    stage = value.get("handoff_stage")
    expected = (
        {
            "begin": _BEGIN_KEYS,
            "submit": _SUBMIT_KEYS,
            "cancel": _CANCEL_KEYS,
        }.get(stage)
        if isinstance(stage, str)
        else None
    )
    if expected is None or tuple(value) != expected:
        del value
        raise _input_error("The request keys or key order are invalid for its stage.")
    try:
        validated = STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER.validate_python(
            value,
            strict=True,
        )
    except ValidationError:
        del value
        raise _input_error("The request failed its strict stage contract.") from None
    del value
    return validated


def steam_browser_pairing_data(issue: SteamBrowserPairingIssue) -> dict[str, Any]:
    return {
        "operation": "research_report_igdb_steam_store_browser_page_pairing",
        "pairing_id": issue.pairing_id,
        "pairing_token": issue.pairing_token,
        "bridge_nonce": issue.bridge_nonce,
        "expires_at": issue.expires_at.isoformat().replace("+00:00", "Z"),
        "capture_protocol": CAPTURE_PROTOCOL,
        "research_object": issue.composite.ordered_dict(),
    }


def steam_browser_cancel_data(
    request: SteamBrowserHandoffCancelRequest,
) -> dict[str, Any]:
    return {
        "operation": "research_report_igdb_steam_store_browser_page_pairing_cancel",
        "pairing_id": request.pairing_id,
        "cancelled": True,
        "cancel_reason": request.cancel_reason,
    }


def steam_browser_report_run_data(
    submission: SteamBrowserSubmission,
    result: SelectedIgdbSteamBrowserResearchReportResult,
) -> dict[str, Any]:
    composite = submission.composite
    direct_request = SelectedIgdbSteamResearchReportRequest(
        igdb_id=composite.igdb_id,
        selected_title=composite.selected_title,
        steam_app_id=composite.steam_app_id,
        steam_expected_title=composite.steam_expected_title,
        research_object_revision=composite.research_object_revision,
    )
    direct_result = SelectedIgdbSteamResearchReportResult(
        research_sources=result.research_sources,
        report_result=result.report_result,
    )
    base = selected_igdb_steam_research_report_run_data(
        direct_request,
        direct_result,
    )
    return {
        "operation": "research_report_igdb_steam_store_browser_page_run",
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


def _input_error(message: str) -> SteamBrowserHandoffApiError:
    return SteamBrowserHandoffApiError("input_validation", message, 400)


def _too_large() -> SteamBrowserHandoffApiError:
    return SteamBrowserHandoffApiError(
        "source_response_too_large",
        "The Steam browser-handoff request exceeded its exact byte bound.",
        413,
    )
