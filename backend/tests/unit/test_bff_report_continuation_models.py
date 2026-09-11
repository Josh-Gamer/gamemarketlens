"""Closed continuation payloads, original limits and safe control projections."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_models import BrowserHandoff
from game_market_intel.api.bff_report_continuation_models import (
    MAX_CONTROL_BYTES,
    MAX_SUBMIT_BYTES,
    ContinuationRoute,
    continuation_request,
    control_response,
)

COMPOSITE: dict[str, Any] = dict(
    igdb_id=1942,
    selected_title="Synthetic Quest",
    steam_app_id=1145360,
    steam_expected_title="Synthetic Quest",
    research_object_revision=1,
)
PAIR: dict[str, Any] = dict(
    pairing_id="p" * 22, pairing_token="t" * 43, bridge_nonce="n" * 22
)


def payload(route: ContinuationRoute, stage: str = "begin") -> dict[str, Any]:
    if route == "create":
        return {}
    if route == "run":
        return {"regeneration_intent_id": "r" * 43}
    if route == "regeneration" and stage == "begin":
        return dict(handoff_stage=stage, regeneration_intent_id="r" * 43)
    if stage == "begin":
        return dict(COMPOSITE, handoff_stage=stage)
    if stage == "cancel":
        return dict(
            COMPOSITE, **PAIR, handoff_stage=stage, cancel_reason="user_cancelled"
        )
    return dict(
        COMPOSITE,
        **PAIR,
        handoff_stage="submit",
        capture_method="webextension_active_tab",
        capture_protocol="steam_store_browser_parser_capsule_v1",
        page_url="https://store.steampowered.com/app/1145360/",
        page_html="<html/>",
    )


@pytest.mark.parametrize("route", ["create", "run", "initial", "regeneration"])
@pytest.mark.parametrize(
    "field",
    [
        "owner_user_id",
        "session_id",
        "parent_report_id",
        "scope_sha256",
        "regeneration_descriptor",
        "prompt",
        "model",
        "url",
        "refinement_note",
    ],
)
def test_injected_authority_or_configuration_is_rejected(
    route: ContinuationRoute,
    field: str,
) -> None:
    value = payload(route)
    value[field] = "injected"
    with pytest.raises(common.RejectedRequest):
        continuation_request(json.dumps(value).encode(), route)


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"null",
        b"{}{}",
        b'{"a":1,"\\u0061":2}',
        b'{"x":NaN}',
        b'{"x":Infinity}',
        b'{"x":1e999}',
        b"\xef\xbb\xbf{}",
        b'{"x":"\xff"}',
        b'{"x":"\\ud800"}',
        b'{"x":' + b"[" * 32 + b"0" + b"]" * 32 + b"}",
        b'{"x":[' + b"0," * 4095 + b"0]}",
    ],
)
def test_bounded_json_rejects_before_original_models(body: bytes) -> None:
    with pytest.raises(common.RejectedRequest) as error:
        continuation_request(body, "initial")
    assert error.value.status == 400


@pytest.mark.parametrize(
    ("route", "stage"),
    [
        ("create", "begin"),
        ("run", "begin"),
        ("initial", "begin"),
        ("initial", "cancel"),
        ("regeneration", "begin"),
        ("regeneration", "cancel"),
    ],
)
def test_control_limit_and_unordered_object_keys(
    route: ContinuationRoute, stage: str
) -> None:
    value = payload(route, stage)
    body = json.dumps(dict(reversed(list(value.items())))).encode()
    padded = body + b" " * (MAX_CONTROL_BYTES - len(body))
    assert continuation_request(padded, route).model_dump() == value
    with pytest.raises(common.RejectedRequest) as error:
        continuation_request(padded + b" ", route)
    assert error.value.status == 413


@pytest.mark.parametrize("route", ["initial", "regeneration"])
def test_submit_outer_budget_preserves_html_scalar_and_byte_limits(
    route: ContinuationRoute,
) -> None:
    value = payload(route, "submit")
    value["page_html"] = "\U0001f600" * 32768
    body = json.dumps(value, ensure_ascii=False).encode()
    assert len(body) > MAX_CONTROL_BYTES
    padded = body + b" " * (MAX_SUBMIT_BYTES - len(body))
    assert continuation_request(padded, route).page_html == value["page_html"]  # type: ignore[union-attr]
    with pytest.raises(common.RejectedRequest) as error:
        continuation_request(padded + b" ", route)
    assert error.value.status == 413
    value["page_html"] += "x"
    with pytest.raises(common.RejectedRequest):
        continuation_request(json.dumps(value, ensure_ascii=False).encode(), route)
    value["page_html"], value["page_url"] = "", "x" * 2049
    with pytest.raises(common.RejectedRequest):
        continuation_request(json.dumps(value).encode(), route)


def test_cancel_projection_and_closed_provenance() -> None:
    response = control_response(
        {
            "operation": "research_report_igdb_steam_store_browser_page_pairing_cancel",
            "pairing_id": "p" * 22,
            "cancelled": True,
            "cancel_reason": "user_cancelled",
        }
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    for field, value in (("owner", "private"), ("regeneration_descriptor", {})):
        projected = json.loads(bytes(response.body))["data"]
        projected[field] = value
        with pytest.raises(ValueError):
            control_response(projected)
    with pytest.raises(ValidationError):
        BrowserHandoff.model_validate(
            {
                "method": "webextension_active_tab",
                "capture_protocol": "steam_store_browser_parser_capsule_v1",
                "explicit_user_action": "send_current_steam_page",
                "user_completion_attestation": "manual_provider_access_outside_gmi",
                "backend_fetched_accepted_page": False,
                "challenge_automation_performed": True,
                "cookie_or_account_state_imported": False,
                "raw_capture_retained": False,
            }
        )
