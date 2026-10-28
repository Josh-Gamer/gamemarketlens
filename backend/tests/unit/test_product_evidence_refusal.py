"""Explicit refusal receipts preserve accounting and never reclassify old failures."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_product_status import job_status_response, public_job
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_evidence_refusal import (
    ProductEvidenceRefusal,
    SourceEvidenceGap,
)
from game_market_intel.product_jobs import PublicProductJob
from game_market_intel.research_reports.joint_contract import STREAMS, SourceOutcome

if TYPE_CHECKING:
    from test_daily_product_invocation import binding
    from test_daily_product_usage import NOW, attempt, usage
    from test_product_reading_outcome import job
else:
    from tests.unit.test_daily_product_invocation import binding
    from tests.unit.test_daily_product_usage import NOW, attempt, usage
    from tests.unit.test_product_reading_outcome import job


def gaps() -> tuple[SourceOutcome, ...]:
    return tuple(
        SourceOutcome(
            stream=stream,
            requested=True,
            disposition="missing",
            coverage=None,
            reason="age_gate" if stream == "steam_store" else "no_data",
            attempt_at=NOW,
            started_at=NOW,
            ended_at=NOW,
            supplier_observed_at=None,
            supplier_updated_at=None,
            attempt_count=1,
            authorized_dispatch_count=1,
            observed_response_count=1,
            received_count=0,
            excluded_count=0,
            retained_count=0,
            binding_reference=None,
            use_grant_reference=None,
            limitations=(),
        )
        for stream in STREAMS
    )


def refusal() -> ProductEvidenceRefusal:
    return ProductEvidenceRefusal.from_outcomes(UUID(int=81), NOW, gaps())


def refused_attempt() -> ProductAttempt:
    return (
        attempt()
        .record_evidence_refusal(refusal(), NOW)
        .fail_after_fencing(NOW + timedelta(seconds=1))
    )


def failed_job(**changes: object) -> PublicProductJob:
    return PublicProductJob.model_validate(
        {
            **job().model_dump(),
            "state": "failed",
            "phase": "sources",
            "report_id": None,
            **changes,
        }
    )


def test_receipt_survives_close_and_json_without_a_success_or_paid_attempt() -> None:
    before = attempt()
    marked = before.record_evidence_refusal(refusal(), NOW)
    assert marked.stages == before.stages
    assert usage(marked) == usage(before)
    closed = refused_attempt()
    retained = ProductAttempt.model_validate_json(closed.model_dump_json())
    assert retained == closed and retained.evidence_refusal == refusal()
    counts = usage(retained)
    assert (
        counts.successful_reports,
        counts.reserved_reports,
        counts.paid_attempts,
        counts.reserved_attempts,
        counts.spent_units,
        counts.held_units,
    ) == (0, 0, 0, 0, 0, 0)
    assert retained.original is None and retained.result is None
    assert "successful_report" not in json.loads(retained.model_dump_json())


def test_old_json_does_not_gain_a_refusal_from_zero_cost_or_failure() -> None:
    closed = attempt().fail_after_fencing(NOW + timedelta(seconds=1))
    raw = closed.model_dump_json()
    assert "evidence_refusal" not in raw
    assert ProductAttempt.model_validate_json(raw).model_dump_json() == raw
    assert "evidence_refusal" not in public_job(failed_job(), closed)


@pytest.mark.parametrize("change", ["acquired", "retained", "order", "count"])
def test_acquired_evidence_and_incomplete_inventories_cannot_be_refused(
    change: str,
) -> None:
    outcomes = gaps()
    if change == "acquired":
        source = SourceOutcome.model_validate(
            {
                **outcomes[0].model_dump(),
                "disposition": "acquired",
                "coverage": "partial",
                "reason": "partial_evidence",
                "retained_count": 1,
            }
        )
        outcomes = (source, *outcomes[1:])
    elif change == "retained":
        source = outcomes[0].model_copy(update={"retained_count": 1})
        outcomes = (source, *outcomes[1:])
    elif change == "order":
        outcomes = tuple(reversed(outcomes))
    else:
        outcomes = outcomes[:-1]
    with pytest.raises(ValueError):
        ProductEvidenceRefusal.from_outcomes(UUID(int=81), NOW, outcomes)


@pytest.mark.parametrize(
    "reason", ["substantive_evidence", "partial_evidence", "private"]
)
def test_only_allowlisted_missing_reason_codes_are_retained(reason: str) -> None:
    with pytest.raises(ValidationError):
        SourceEvidenceGap.model_validate({"stream": "igdb", "reason": reason})


def test_receipt_does_not_allow_new_dispatch_or_claim() -> None:
    marked = attempt().record_evidence_refusal(refusal(), NOW)
    assert marked.record_evidence_refusal(refusal(), NOW) == marked
    with pytest.raises(ValueError, match="dispatch"):
        marked.dispatch("extraction", NOW)
    with pytest.raises(ValueError, match="claim"):
        marked.claim_bound(binding(), NOW)
    with pytest.raises(ValueError):
        marked.record_evidence_refusal(
            ProductEvidenceRefusal.from_outcomes(UUID(int=82), NOW, gaps()), NOW
        )


def test_dispatched_closed_future_and_nonreport_work_cannot_gain_a_receipt() -> None:
    for value in (
        attempt().dispatch("extraction", NOW),
        attempt().fail_after_fencing(NOW),
        attempt(kind="translation"),
    ):
        with pytest.raises(ValueError):
            value.record_evidence_refusal(refusal(), NOW)
    with pytest.raises(ValueError):
        attempt().record_evidence_refusal(
            ProductEvidenceRefusal.from_outcomes(
                UUID(int=81), NOW + timedelta(seconds=1), gaps()
            ),
            NOW,
        )


def test_late_invocation_keeps_unknown_fees_and_removes_no_call_explanation() -> None:
    claimed = attempt().claim_bound(binding(), NOW)
    marked = claimed.record_evidence_refusal(refusal(), NOW)
    closed = marked.fail_after_fencing(NOW + timedelta(seconds=1))
    # A claim without transport proof still holds risk and cannot claim no call.
    assert closed.held_units == 10 and not closed.dispatched
    assert "evidence_refusal" not in public_job(failed_job(), closed)
    late = closed.confirm_invocation(binding(), NOW + timedelta(seconds=2))
    assert late.evidence_refusal == refusal()
    assert usage(late).paid_attempts == 1 and late.held_units == 10
    assert late.result is None and not late.successful_report
    assert "evidence_refusal" not in public_job(failed_job(), late)


def test_status_and_library_share_safe_saved_reason_without_private_input() -> None:
    value = refused_attempt()
    before = value.model_dump_json()
    response = job_status_response(failed_job(), value)
    data = json.loads(bytes(response.body))["data"]
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert data["state"] == "failed" and data["report_id"] is None
    receipt = data["evidence_refusal"]
    assert receipt == public_job(failed_job(), value)["evidence_refusal"]
    assert set(receipt) == {"version", "reason", "sources"}
    assert receipt["reason"] == "insufficient_evidence"
    assert receipt["sources"][2] == {"stream": "steam_store", "reason": "age_gate"}
    assert value.model_dump_json() == before


def test_terminal_admission_replay_preserves_the_saved_refusal() -> None:
    from game_market_intel.api.bff_product_job_response import job_admission_response
    from game_market_intel.product_jobs import ProductJobAccepted

    job_value = failed_job()
    attempt_value = refused_attempt()
    accepted = ProductJobAccepted(accepted=True, replayed=True, job=job_value)
    response = job_admission_response(accepted, attempt_value)
    status = job_status_response(job_value, attempt_value)
    assert response.status_code == status.status_code == 200
    assert response.body == status.body
    assert response.headers["location"].endswith(str(job_value.request_id))
    assert response.headers["x-gml-product-request"] == str(job_value.request_id)
    assert response.headers["cache-control"] == "no-store"
    missing = job_admission_response(accepted)
    assert "evidence_refusal" not in json.loads(bytes(missing.body))["data"]


@pytest.mark.parametrize(
    "changes",
    [
        {"request_id": UUID(int=2)},
        {"state": "cancelled"},
        {"state": "expired"},
        {"cancellation_requested_at": NOW},
        {"execution_started_at": NOW + timedelta(seconds=1)},
        {"closed_at": NOW + timedelta(minutes=40)},
    ],
)
def test_refusal_does_not_override_different_work_cancellation_or_deadline(
    changes: dict[str, object],
) -> None:
    projected = public_job(failed_job(**changes), refused_attempt())
    assert "evidence_refusal" not in projected
