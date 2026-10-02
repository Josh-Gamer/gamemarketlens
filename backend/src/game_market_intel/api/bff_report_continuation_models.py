"""Strict continuation requests using original handoff and regeneration models."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_research_http_common import validate_json_object
from game_market_intel.api.report_regeneration import (
    RegenerationBrowserBeginRequest,
    RegenerationIntentRunRequest,
)
from game_market_intel.research_reports.joint_access import SteamAccessDecision
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffSubmitRequest,
)

MAX_CONTROL_BYTES = 65_536
MAX_SUBMIT_BYTES = 262_144
type ContinuationRoute = Literal["initial", "create", "run", "regeneration"]
type BrowserRequest = (
    SteamBrowserHandoffBeginRequest
    | SteamBrowserHandoffSubmitRequest
    | SteamBrowserHandoffCancelRequest
    | RegenerationBrowserBeginRequest
)


class BffRegenerationRunRequest(RegenerationIntentRunRequest):
    """Private BFF decision; legacy continuation inputs remain unchanged."""

    steam_access_decision: SteamAccessDecision | None = None


type ContinuationRequest = BrowserRequest | RegenerationIntentRunRequest | EmptyRequest


class EmptyRequest(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")


_INITIAL: TypeAdapter[BrowserRequest] = TypeAdapter(
    Annotated[
        SteamBrowserHandoffBeginRequest
        | SteamBrowserHandoffSubmitRequest
        | SteamBrowserHandoffCancelRequest,
        Field(discriminator="handoff_stage"),
    ]
)
_REGENERATION: TypeAdapter[BrowserRequest] = TypeAdapter(
    Annotated[
        RegenerationBrowserBeginRequest
        | SteamBrowserHandoffSubmitRequest
        | SteamBrowserHandoffCancelRequest,
        Field(discriminator="handoff_stage"),
    ]
)


def continuation_request(body: bytes, route: ContinuationRoute) -> ContinuationRequest:
    limit = (
        MAX_SUBMIT_BYTES if route in ("initial", "regeneration") else MAX_CONTROL_BYTES
    )
    value = validate_json_object(body, limit)
    if value.get("handoff_stage") != "submit" and len(body) > MAX_CONTROL_BYTES:
        raise common.RejectedRequest(413)
    try:
        if route == "create":
            return EmptyRequest.model_validate_json(body, strict=True)
        if route == "run":
            model = (
                BffRegenerationRunRequest
                if "steam_access_decision" in value
                else RegenerationIntentRunRequest
            )
            return model.model_validate_json(body, strict=True)
        if route == "initial":
            return _INITIAL.validate_json(body, strict=True)
        if route == "regeneration":
            return _REGENERATION.validate_json(body, strict=True)
        raise ValueError
    except (ValueError, TypeError):
        raise common.RejectedRequest() from None


def control_response(data: dict[str, Any]) -> Response:
    # Data originates only in the original pure issue/cancel projections.
    operation = data.get("operation")
    if not isinstance(operation, str):
        raise ValueError("Invalid continuation projection.")
    if operation == "research_report_regeneration_intent_create":
        expected = {
            "operation",
            "regeneration_intent_id",
            "parent_report_id",
            "generation_operation",
            "report_family",
            "execution_kind",
            "expires_at",
            "research_object",
        }
    elif operation in {
        "research_report_igdb_steam_store_browser_page_pairing",
        "research_report_igdb_steam_store_player_feedback_browser_page_pairing",
        "research_report_regeneration_igdb_steam_store_browser_page_pairing",
        "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing",
    }:
        expected = {
            "operation",
            "pairing_id",
            "pairing_token",
            "bridge_nonce",
            "expires_at",
            "capture_protocol",
            "research_object",
        }
    elif operation in {
        "research_report_igdb_steam_store_browser_page_pairing_cancel",
        "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel",
        "research_report_regeneration_igdb_steam_store_browser_page_pairing_cancel",
        "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing_cancel",
    }:
        expected = {"operation", "pairing_id", "cancelled", "cancel_reason"}
    else:
        raise ValueError("Invalid continuation projection.")
    if set(data) != expected:
        raise ValueError("Invalid continuation projection.")
    body = json.dumps(
        {"data": data, "warnings": [], "errors": []},
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_CONTROL_BYTES:
        raise ValueError("Continuation response budget exceeded.")
    return Response(
        body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
    )
