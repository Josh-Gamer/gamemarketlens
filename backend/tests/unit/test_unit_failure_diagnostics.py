"""Finite unit/selection diagnoses identify failures without retaining content."""

from __future__ import annotations

import json
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    diagnostic_translation_failure,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_synthesis import _unique_subset
from game_market_intel.research_reports.report_language import TranslationSource
from game_market_intel.research_reports.translation_anchors import (
    TranslationUnitFailure,
    protect_translation,
)

PRIVATE = "PRIVATE_SOURCE_REPLY_COOKIE"
UNIT = "fact-123456789abc"
REFERENCE = "11111111-1111-4111-8111-111111111111"


def observe(error: Exception) -> list[dict[str, Any]]:
    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    @app.post("/api/v1/research-reports/available-sources")
    def fail() -> Response:
        if isinstance(error, TranslationUnitFailure):
            diagnostic_translation_failure(error, progress="failed_after_settlement")
            return Response(status_code=200)
        return _service_failure(error)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/research-reports/available-sources",
            headers={"X-GML-Request-ID": REFERENCE, "Cookie": PRIVATE},
            content=PRIVATE,
        )
    assert response.status_code == (
        200 if isinstance(error, TranslationUnitFailure) else 503
    )
    assert response.headers["x-gml-request-id"] == REFERENCE
    assert PRIVATE not in "".join(receipts) + response.text
    return [json.loads(row) for row in receipts]


def test_bound_unit_counts_keep_cause_but_not_source_or_reply() -> None:
    protected = protect_translation(
        TranslationSource(UNIT, PRIVATE + " 1234 / 5678", (), True)
    )
    first, second = (token for token, _ in protected.anchors)
    translated = f"{PRIVATE} {first} {first} 999 [[GML_ANCHOR_broken"
    counts = protected.diagnostic_counts(translated)
    assert counts == {
        "anchors_expected": 2,
        "anchors_missing": 1,
        "anchors_extra": 1,
        "unprotected_digits": 3,
        "malformed_prefixes": 1,
    }
    try:
        protected.restore(translated)
    except ValueError as cause:
        error = TranslationUnitFailure(UNIT, 6, counts)
        error.__cause__ = cause
    else:
        raise AssertionError("Invalid protected anchors must remain rejected.")
    failure = next(
        row for row in observe(error) if row["event"] == "translation_failed"
    )
    assert failure["unit_id"] == UNIT and failure["unit_index"] == 6
    assert failure["reason"] == "protected_anchor"
    assert all(failure[key] == value for key, value in counts.items())
    assert first not in json.dumps(failure) and second not in json.dumps(failure)
    assert "1234 / 5678" not in json.dumps(failure)


@pytest.mark.parametrize("unit,index", [(PRIVATE, 0), (UNIT, -1), (UNIT, 64)])
def test_unknown_unit_or_index_cannot_enter_log(unit: str, index: int) -> None:
    error = TranslationUnitFailure(unit, index, {"anchors_expected": 2})
    failure = next(
        row for row in observe(error) if row["event"] == "translation_failed"
    )
    assert "unit_id" not in failure and "anchors_expected" not in failure


def test_diagnostic_counts_reject_unknown_keys_and_noninteger_values() -> None:
    error = TranslationUnitFailure(
        UNIT,
        0,
        cast(Any, {"anchors_missing": True, "anchors_extra": PRIVATE, PRIVATE: 1}),
    )
    failure = next(
        row for row in observe(error) if row["event"] == "translation_failed"
    )
    assert failure["unit_id"] == UNIT
    assert "anchors_missing" not in failure and "anchors_extra" not in failure


@pytest.mark.parametrize(
    "values,reason",
    [
        (("known", "known"), "fact_selection_duplicate"),
        ((PRIVATE,), "fact_selection_unknown"),
    ],
)
def test_joint_stop_preserves_specific_selection_failure(
    values: tuple[str, ...], reason: str
) -> None:
    try:
        _unique_subset(values, {"known"})
    except JointStop as error:
        rows = observe(error)
    else:
        raise AssertionError("Invalid selection must remain rejected.")
    boundary = next(row for row in rows if row["event"] == "research_boundary_failed")
    detail = next(row for row in rows if row["event"] == "result_validation_failed")
    assert boundary["reason"] == "internal_contract"
    assert boundary["locations"][-1][0] == "research_reports.joint_synthesis"
    assert detail["reason"] == reason
    assert detail["validation_phase"] == "fact_selection"
    assert detail["validation_kind"] == "value_validation"
    assert detail["request_id"] == boundary["request_id"] == REFERENCE


def test_unknown_suppressed_context_remains_private_and_bounded() -> None:
    class PrivateObject:
        def __str__(self) -> str:
            raise AssertionError("Must not format arbitrary exception arguments.")

    error = JointStop("internal_contract")
    error.__context__ = ValueError(PrivateObject())
    error.__context__.__context__ = error
    detail = next(
        row for row in observe(error) if row["event"] == "result_validation_failed"
    )
    assert detail["reason"] == "unclassified"
