"""Pre-collection denials preserve safe reasons without exposing database inputs."""

from __future__ import annotations

import json
from typing import Any, cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.itad_prices import ItadErrorCategory, ItadSourceError
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

PRIVATE = "PRIVATE_SQL_CONNECTION_GAME_INPUT"
REFERENCE = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize(
    "category,status,public_code",
    [
        ("itad_request_rejected", 503, "itad_unavailable"),
        ("itad_identity_mismatch", 409, "itad_identity_mismatch"),
        ("itad_permission", 503, "itad_permission"),
        ("itad_timeout", 504, "itad_timeout"),
        ("itad_response_invalid", 503, "itad_response_invalid"),
    ],
)
def test_itad_internal_rejection_preserves_public_error_contract(
    category: ItadErrorCategory, status: int, public_code: str
) -> None:
    response = _service_failure(ItadSourceError(category))
    assert response.status_code == status
    body = json.loads(bytes(response.body))
    assert body["errors"][0]["code"] == public_code
    assert "itad_request_rejected" not in str(body)


@pytest.mark.parametrize("kind", ["manifest", "unexpected", "untrusted_reason"])
def test_research_boundary_failure_is_finite_and_keeps_denial(
    kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    @app.post("/api/v1/research-reports/available-sources")
    def fail() -> Response:
        try:
            if kind == "unexpected":
                raise RuntimeError(PRIVATE)
            if kind == "untrusted_reason":
                raise JointStop(cast(Any, PRIVATE))
            monkeypatch.setattr(
                ResearchTrialAdmission,
                "command",
                lambda *args: {"outcome": "unavailable"},
            )
            admission = ResearchTrialAdmission(cast(Any, None), UUID(REFERENCE))
            admission.manifest(
                cast(Any, None),
                revision=1,
                igdb_id=1950,
                selected_title=PRIVATE,
            )
        except Exception as error:
            return _service_failure(error)
        raise AssertionError("Expected manifest denial.")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/research-reports/available-sources",
            headers={"X-GML-Request-ID": REFERENCE},
        )
    assert response.status_code == 503
    assert response.json()["errors"][0]["code"] == "service_unavailable"
    failure = next(
        json.loads(row)
        for row in receipts
        if json.loads(row)["event"] == "research_boundary_failed"
    )
    assert failure["request_id"] == REFERENCE
    assert failure["reason"] == (
        "identity_admission" if kind == "manifest" else "unclassified"
    )
    if kind == "manifest":
        assert failure["locations"][-1][0] == "storage.postgresql.research_trial"
    else:
        assert failure["locations"] == []
    assert PRIVATE not in "".join(receipts) + response.text
