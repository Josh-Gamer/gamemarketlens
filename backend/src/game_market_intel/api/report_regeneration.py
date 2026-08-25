"""Strict public contracts for single-use same-scope report regeneration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from game_market_intel.services.report_regeneration_intents import (
    REGENERATION_INTENT_ID_PATTERN,
    RegenerationBrowserCapability,
    RegenerationIntentIssue,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffSubmitRequest,
    SteamBrowserPairingIssue,
)

REPORT_REGENERATION_INTENT_CREATE_PATH = (
    "/api/research-reports/history/{report_id}/regeneration-intents"
)
REPORT_REGENERATION_DIRECT_RUN_PATH = "/api/research-reports/regeneration-intents/run"
REPORT_REGENERATION_STEAM_STORE_USER_PAGE_PATH = (
    "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"
)
REPORT_REGENERATION_PLAYER_FEEDBACK_USER_PAGE_PATH = (
    "/api/research-reports/regeneration-intents/"
    "igdb-steam-store-player-feedback/user-page"
)
MAX_REGENERATION_INTENT_REQUEST_BYTES = 64 * 1024
MAX_REGENERATION_BROWSER_REQUEST_BYTES = 262_144
MAX_REGENERATION_INTENT_RESPONSE_BYTES = 64 * 1024

_BEGIN_KEYS = ("handoff_stage", "regeneration_intent_id")
_SUBMIT_KEYS = (
    "handoff_stage",
    "igdb_id",
    "selected_title",
    "steam_app_id",
    "steam_expected_title",
    "research_object_revision",
    "pairing_id",
    "pairing_token",
    "bridge_nonce",
    "capture_method",
    "capture_protocol",
    "page_url",
    "page_html",
)
_CANCEL_KEYS = (
    "handoff_stage",
    "igdb_id",
    "selected_title",
    "steam_app_id",
    "steam_expected_title",
    "research_object_revision",
    "pairing_id",
    "pairing_token",
    "bridge_nonce",
    "cancel_reason",
)


class _RegenerationApiModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


class RegenerationIntentRunRequest(_RegenerationApiModel):
    regeneration_intent_id: str = Field(
        pattern=REGENERATION_INTENT_ID_PATTERN, repr=False
    )


class RegenerationBrowserBeginRequest(_RegenerationApiModel):
    handoff_stage: Literal["begin"]
    regeneration_intent_id: str = Field(
        pattern=REGENERATION_INTENT_ID_PATTERN, repr=False
    )


type RegenerationBrowserRequest = (
    RegenerationBrowserBeginRequest
    | SteamBrowserHandoffSubmitRequest
    | SteamBrowserHandoffCancelRequest
)

_RUN_ADAPTER: TypeAdapter[RegenerationIntentRunRequest] = TypeAdapter(
    RegenerationIntentRunRequest
)
_BEGIN_ADAPTER: TypeAdapter[RegenerationBrowserBeginRequest] = TypeAdapter(
    RegenerationBrowserBeginRequest
)


@dataclass(frozen=True)
class ReportRegenerationApiError(ValueError):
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


async def parse_regeneration_intent_run_request(
    request: Request,
) -> RegenerationIntentRunRequest:
    value = await _strict_json_object(
        request,
        byte_limit=MAX_REGENERATION_INTENT_REQUEST_BYTES,
        too_large_message="The regeneration-intent request exceeded its byte bound.",
    )
    if tuple(value) != ("regeneration_intent_id",):
        raise _input_error("The regeneration-intent request keys are invalid.")
    try:
        return _RUN_ADAPTER.validate_python(value, strict=True)
    except ValidationError:
        raise _input_error(
            "The regeneration-intent request failed its strict contract."
        ) from None


async def parse_regeneration_browser_request(
    request: Request,
) -> RegenerationBrowserRequest:
    value = await _strict_json_object(
        request,
        byte_limit=MAX_REGENERATION_BROWSER_REQUEST_BYTES,
        too_large_message=(
            "The browser-assisted regeneration request exceeded its byte bound."
        ),
    )
    stage = value.get("handoff_stage")
    if stage == "begin":
        if tuple(value) != _BEGIN_KEYS:
            raise _input_error(
                "The browser-assisted regeneration begin keys are invalid."
            )
        adapter: TypeAdapter[Any] = _BEGIN_ADAPTER
    elif stage == "submit":
        if tuple(value) != _SUBMIT_KEYS:
            raise _input_error(
                "The browser-assisted regeneration submit keys are invalid."
            )
        adapter = STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER
    elif stage == "cancel":
        if tuple(value) != _CANCEL_KEYS:
            raise _input_error(
                "The browser-assisted regeneration cancel keys are invalid."
            )
        adapter = STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER
    else:
        raise _input_error("The browser-assisted regeneration stage is invalid.")
    try:
        validated = adapter.validate_python(value, strict=True)
    except ValidationError:
        raise _input_error(
            "The browser-assisted regeneration request failed its strict contract."
        ) from None
    if not isinstance(
        validated,
        (
            RegenerationBrowserBeginRequest,
            SteamBrowserHandoffSubmitRequest,
            SteamBrowserHandoffCancelRequest,
        ),
    ):
        raise _input_error(
            "The browser-assisted regeneration request failed its strict contract."
        )
    return validated


async def _strict_json_object(
    request: Request,
    *,
    byte_limit: int,
    too_large_message: str,
) -> dict[str, Any]:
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
        if declared > byte_limit:
            raise ReportRegenerationApiError(
                "source_response_too_large", too_large_message, 413
            )
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > byte_limit:
            del body
            raise ReportRegenerationApiError(
                "source_response_too_large", too_large_message, 413
            )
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
        raise _input_error("The request body must be one strict JSON object.")
    return value


def regeneration_intent_data(issue: RegenerationIntentIssue) -> dict[str, Any]:
    return {
        "operation": "research_report_regeneration_intent_create",
        "regeneration_intent_id": issue.regeneration_intent_id,
        "parent_report_id": issue.binding.parent_report_id,
        "generation_operation": issue.binding.generation_operation,
        "report_family": issue.binding.report_family,
        "execution_kind": issue.binding.execution_kind,
        "expires_at": issue.expires_at.isoformat().replace("+00:00", "Z"),
        "research_object": {
            "research_object_id": issue.binding.research_object_id,
            "title": issue.binding.research_object_title,
        },
    }


def regeneration_browser_pairing_data(
    issue: SteamBrowserPairingIssue,
    capability: RegenerationBrowserCapability,
) -> dict[str, Any]:
    operation = (
        "research_report_regeneration_igdb_steam_store_browser_page_pairing"
        if capability == "steam_store_profile"
        else (
            "research_report_regeneration_igdb_steam_store_player_feedback_"
            "browser_page_pairing"
        )
    )
    return {
        "operation": operation,
        "pairing_id": issue.pairing_id,
        "pairing_token": issue.pairing_token,
        "bridge_nonce": issue.bridge_nonce,
        "expires_at": issue.expires_at.isoformat().replace("+00:00", "Z"),
        "capture_protocol": CAPTURE_PROTOCOL,
        "research_object": issue.composite.ordered_dict(),
    }


def regeneration_browser_cancel_data(
    request: SteamBrowserHandoffCancelRequest,
    capability: RegenerationBrowserCapability,
) -> dict[str, Any]:
    operation = (
        "research_report_regeneration_igdb_steam_store_browser_page_pairing_cancel"
        if capability == "steam_store_profile"
        else (
            "research_report_regeneration_igdb_steam_store_player_feedback_"
            "browser_page_pairing_cancel"
        )
    )
    return {
        "operation": operation,
        "pairing_id": request.pairing_id,
        "cancelled": True,
        "cancel_reason": request.cancel_reason,
    }


def _input_error(message: str) -> ReportRegenerationApiError:
    return ReportRegenerationApiError("input_validation", message, 400)
