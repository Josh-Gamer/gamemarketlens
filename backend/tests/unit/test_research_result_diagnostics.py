"""Result validation diagnoses preserve denial and never retain private inputs."""

from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, ValidationError
from starlette.responses import Response

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.request_diagnostics import RequestDiagnostics

PRIVATE = "PRIVATE_MODEL_SOURCE_COOKIE_AND_EXCEPTION"
REFERENCE = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        (
            "Critic quote selection is outside its candidates.",
            "critic_candidate_mismatch",
        ),
        ("Critic original was changed.", "critic_original_mismatch"),
        (
            "Critic quote selection has an ineligible candidate.",
            "critic_ineligible",
        ),
        (
            "Critic quote selection is outside its supplier band.",
            "critic_band_mismatch",
        ),
        ("Critic opinion failed its bounded trust filter.", "critic_opinion_filter"),
        (
            "First edition has no available terminal receipt.",
            "study_terminal_unavailable",
        ),
        (PRIVATE, "unclassified"),
    ],
)
def test_result_failure_is_correlated_and_content_free(
    message: str, reason: str
) -> None:
    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    def validate_selection() -> None:
        raise ValueError(message)

    @app.post("/api/v1/research-reports/available-sources")
    def fail() -> Response:
        try:
            validate_selection()
        except ValueError as error:
            return _service_failure(error)
        raise AssertionError("Expected rejected selection.")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/research-reports/available-sources",
            headers={"X-GML-Request-ID": REFERENCE, "Cookie": PRIVATE},
            content=PRIVATE,
        )
    assert response.status_code == 503
    assert response.json()["errors"][0]["code"] == "report_result_unavailable"
    assert response.headers["x-gml-request-id"] == REFERENCE
    rows = [json.loads(line) for line in receipts]
    failure = next(row for row in rows if row["event"] == "result_validation_failed")
    assert failure["request_id"] == REFERENCE
    assert failure["validation_phase"] == "critic_selection"
    assert failure["validation_kind"] == "value_validation"
    assert failure["reason"] == reason
    assert PRIVATE not in "".join(receipts) + response.text
    assert "Traceback" not in "".join(receipts)


def test_schema_failure_does_not_log_input_or_field_location() -> None:
    class PrivateOutput(BaseModel):
        private_field_name: str = Field(max_length=2)

    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    @app.post("/api/v1/research-reports/available-sources")
    def fail() -> Response:
        try:
            PrivateOutput(private_field_name=PRIVATE)
        except ValidationError as error:
            return _service_failure(error)
        raise AssertionError("Expected invalid output.")

    with TestClient(app) as client:
        response = client.post("/api/v1/research-reports/available-sources")
    assert response.status_code == 503
    rows = [json.loads(line) for line in receipts]
    failure = next(row for row in rows if row["event"] == "result_validation_failed")
    assert failure["validation_kind"] == "schema_validation"
    assert failure["reason"] == "schema_string_too_long"
    assert PRIVATE not in "".join(receipts)
    assert "private_field_name" not in "".join(receipts)
