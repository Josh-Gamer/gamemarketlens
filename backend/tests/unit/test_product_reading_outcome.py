"""Read-only reader wording must not relabel accounting or uncertain execution."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.api.bff_product_runtime import product_status
from game_market_intel.api.bff_product_status import job_status_response
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_jobs import PublicProductJob

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, attempt, run_stages
else:
    from tests.unit.test_daily_product_usage import NOW, attempt, run_stages


def saved_attempt(interrupted: bool) -> ProductAttempt:
    value = attempt()
    if interrupted:
        value = value.dispatch("extraction", NOW).settle(
            "extraction", 1, NOW + timedelta(seconds=1)
        )
        value = value.dispatch("synthesis", NOW + timedelta(seconds=2)).settle(
            "synthesis", 1, NOW + timedelta(seconds=3)
        )
    else:
        value = run_stages(value)
    return value.bind_original(
        "report-000000000001", "a" * 64, NOW + timedelta(seconds=10)
    ).fail_after_fencing(NOW + timedelta(seconds=20))


def job() -> PublicProductJob:
    return PublicProductJob(
        request_id=UUID(int=1),
        kind="report",
        state="partial",
        phase="publication",
        revision=2,
        accepted_at=NOW,
        wait_deadline=NOW + timedelta(minutes=30),
        execution_started_at=NOW,
        execution_deadline=NOW + timedelta(minutes=40),
        closed_at=NOW + timedelta(seconds=20),
        cancellation_requested_at=None,
        report_id="report-000000000001",
    )


@pytest.mark.parametrize("interrupted", [False, True])
def test_saved_content_and_interruption_keep_accounting(interrupted: bool) -> None:
    value = saved_attempt(interrupted)
    before = value.model_dump_json()
    response = job_status_response(job(), value)
    data = json.loads(bytes(response.body))["data"]
    assert data["state"] == "partial"
    assert data["reading_outcome"] == (
        "interrupted" if interrupted else "outputs_received"
    )
    assert value.successful_report is False
    assert value.model_dump_json() == before
    assert response.headers["cache-control"] == "no-store"
    assert "owner_user_id" not in data and "stages" not in data


def test_late_fee_settlement_does_not_prove_output_was_received() -> None:
    value = attempt()
    for stage in ("extraction", "synthesis"):
        value = value.dispatch(stage, NOW).settle(stage, 1, NOW)
    value = value.dispatch("language", NOW).bind_original(
        "report-000000000001", "a" * 64, NOW + timedelta(seconds=10)
    )
    value = value.fail_after_fencing(NOW + timedelta(seconds=20))
    unknown = json.loads(bytes(job_status_response(job(), value).body))["data"]
    assert unknown["state"] == "partial" and "reading_outcome" not in unknown
    value = value.reconcile("language", 2, NOW + timedelta(seconds=30))
    before = value.model_dump_json()
    assert all(row.state == "settled" for row in value.stages)
    data = json.loads(bytes(job_status_response(job(), value).body))["data"]
    assert data["state"] == "partial" and "reading_outcome" not in data
    legacy = product_status(value)
    assert legacy.state == "partial"
    assert legacy.stages[-1].state == "uncertain"
    assert value.successful_report is False
    assert value.model_dump_json() == before


@pytest.mark.parametrize("mismatch", ["missing", "request", "report"])
def test_missing_or_mismatched_saved_context_never_invents_reason(
    mismatch: str,
) -> None:
    value = saved_attempt(False) if mismatch != "missing" else None
    projection = job()
    if mismatch == "request":
        projection = PublicProductJob.model_validate(
            {**projection.model_dump(), "request_id": UUID(int=2)}
        )
    elif mismatch == "report":
        projection = PublicProductJob.model_validate(
            {**projection.model_dump(), "report_id": "report-000000000002"}
        )
    data = json.loads(bytes(job_status_response(projection, value).body))["data"]
    assert "reading_outcome" not in data and data["state"] == "partial"
