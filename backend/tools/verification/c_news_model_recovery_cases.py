"""Native late C fee recovery; synthetic lookup, retained original, no publication.

All clock changes below are isolated due/lease injections. Production recovery
attempts, backoff and absolute deadlines are unchanged.
"""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    check_response,
)
from tools.verification.automatic_recovery_cases import SyntheticLookup
from tools.verification.c_news_cost_uow_cases import application
from tools.verification.c_news_model_cost_cases import COST, ROW
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied

CLAIM = text("SELECT gmi.claim_model_recovery(:lease)")
NEXT = text("SELECT gmi.next_model_recovery()")
FINISH = text("SELECT gmi.finish_model_recovery(:lease,CAST(:check AS jsonb))")
RECORD = text(
    "SELECT gmi.record_model_execution(:owner,'news',:operation,:stage,"
    "CAST(:model AS jsonb),CAST(:observation AS jsonb))"
)
JOB = text(
    "SELECT to_jsonb(j) FROM gmi.model_recovery_jobs j "
    "WHERE kind='news' AND operation_id=:operation AND stage=:stage"
)
REVIEW = text("SELECT gmi.inspect_model_cost_recovery('news',:operation)")


def fixture_due(c, p):
    c.exec_driver_sql("RESET ROLE")
    c.execute(
        text(
            "UPDATE gmi.model_recovery_jobs SET next_at=clock_timestamp() "
            "WHERE kind='news' AND operation_id=:operation AND stage=:stage"
        ),
        p,
    )
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")


def attempt(c, p):
    raw, usage, _ = c.execute(ACCOUNTING, p).one()
    value = ProductAttempt.model_validate_json(json.dumps(raw))
    daily = DailyUsage.model_validate_json(json.dumps(usage))
    assert value.result is None and not value.successful_report
    assert daily.successful_reports == 0 and daily.paid_attempts == 1
    return value, daily


def verify(c, p):
    """Called only after actual C dispatch, unknown close and risk isolation."""
    before = c.execute(COST, p).one()
    raw_before = c.execute(ROW, p).one()
    initial, _ = attempt(c, p)
    assert initial.original is not None and initial.closed_at is None
    review = c.scalar(REVIEW, p)
    assert review["state"]["owner_user_id"] == str(p["owner"])
    assert not {
        "session_id",
        "credential_digest",
        "session_policy",
        "binding_content",
    }.intersection(review["state"])
    assert review["receipts"] == []

    # The real UoW closes the same product after the shared queue is fenced.
    with application(c, p) as (factory, proof):
        with authorization_scope(proof), factory(p["owner"]) as work:
            closed = work.daily_products.fail_after_fencing(p["request"])
            work.commit()
    assert closed.closed_at is not None and closed.original == initial.original
    assert closed.result is None and not closed.successful_report
    closed, daily_before = attempt(c, p)
    held = next(
        s.reserved_units
        for s in closed.stages
        if s.execution is not None
        and s.execution.kind == "news"
        and s.execution.request.stage == p["stage"]
    )

    assert c.scalar(NEXT) is not None
    assert c.scalar(CLAIM, dict(lease=uuid4())) is None
    job = c.scalar(JOB, p)
    assert job["state"] == "waiting" and job["attempts"] == 0
    assert job["held_units"] == held
    assert (
        c.scalar(text("SELECT gmi.enqueue_model_recovery('news',:operation)"), p) == 0
    )
    fixture_due(c, p)
    # Missing response ID never grants a lookup, clears a hold, or counts success.
    assert c.scalar(CLAIM, dict(lease=uuid4())) is None
    missing = c.scalar(JOB, p)
    assert missing["attempts"] == 0 and missing["next_at"] == missing["deadline"]
    assert c.execute(COST, p).one() == before
    assert attempt(c, p) == (closed, daily_before)

    # Attach a late bound response to the SAME execution; never dispatch again.
    from game_market_intel.research_reports.model_execution import ModelRequestBinding

    binding = ModelRequestBinding.model_validate_json(p["model"])
    response_id = "resp_synthetic_" + uuid4().hex
    observation = dict(
        binding=json.loads(p["model"]),
        response_id=response_id,
        status="in_progress",
        response_sha256="d" * 64,
    )
    assert c.scalar(RECORD, p | dict(observation=json.dumps(observation))) is True
    assert c.scalar(JOB, p)["deadline"] == job["deadline"]
    fixture_due(c, p)
    raw_lease = c.scalar(CLAIM, dict(lease=uuid4()))
    lease = RecoveryLease.model_validate_json(json.dumps(raw_lease))
    assert lease.kind == "news" and lease.binding == binding and lease.attempt == 1
    assert c.scalar(CLAIM, dict(lease=uuid4())) is None
    lookup = SyntheticLookup(binding, response_id)
    result = check_response(lease, lookup, clock=lambda: datetime.now(UTC))
    assert result.evidence is not None and lookup.calls == 1
    args = dict(lease=lease.lease_id, check=result.model_dump_json())
    # Another operation or changed counters cannot settle this request.
    wrong = result.model_dump(mode="json")
    wrong["observation"]["binding"]["operation_id"] = str(uuid4())
    denied(c, FINISH, args | dict(check=json.dumps(wrong)), "binding unavailable")
    wrong = result.model_dump(mode="json")
    wrong["evidence"]["amount_usd_nano"] += 1
    denied(c, FINISH, args | dict(check=json.dumps(wrong)), "accounting unavailable")
    assert c.execute(COST, p).one() == before

    with c.begin_nested() as expired:
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text(
                "UPDATE gmi.model_recovery_jobs SET lease_expires=clock_timestamp() "
                "-interval '1 second' WHERE kind='news' AND operation_id=:operation"
            ),
            p,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.scalar(FINISH, args) is False
        assert c.execute(COST, p).one() == before
        expired.rollback()

    with c.begin_nested() as failed:
        failed_check = RecoveryCheck(result="transport_unavailable").model_dump_json()
        assert c.scalar(FINISH, dict(lease=lease.lease_id, check=failed_check)) is True
        assert c.execute(COST, p).one() == before
        assert c.scalar(JOB, p)["state"] == "waiting"
        assert c.scalar(JOB, p)["attempts"] == 1
        assert c.scalar(JOB, p)["deadline"] == job["deadline"]
        failed.rollback()

    amount = result.evidence.amount_usd_nano
    assert amount > 0 and amount < held
    assert c.scalar(FINISH, args) is True
    after = c.execute(COST, p).one()
    assert after == (before[0] + amount, before[1] - held, before[2])
    assert c.scalar(JOB, p)["state"] == "settled"
    settled, usage = attempt(c, p)
    assert settled.closed_at == closed.closed_at
    assert settled.original == initial.original
    assert usage.held_units == daily_before.held_units - held
    assert usage.spent_units == daily_before.spent_units + amount
    assert usage.paid_attempts == daily_before.paid_attempts == 1
    assert usage.reserved_reports == daily_before.reserved_reports == 0
    receipt = c.scalar(REVIEW, p)["receipts"]
    assert len(receipt) == 1
    assert receipt[0]["settled_usd_nano"] == amount
    assert receipt[0]["owner_user_id"] == str(p["owner"])
    assert receipt[0]["prior_state"][p["stage"] + "_state"] == "dispatched"
    assert c.scalar(FINISH, args) is True
    assert c.execute(COST, p).one() == after
    assert attempt(c, p) == (settled, usage)
    assert len(c.scalar(REVIEW, p)["receipts"]) == 1
    row = c.execute(ROW, p).one()
    assert row[0:3] == raw_before[0:3] and row[5:7] == (True, True)
    assert row[3 if p["stage"] == "extraction" else 4] == "settled"
    assert lookup.calls == 1
    return [
        "C " + p["stage"] + ": fenced UoW closure retains original; no success",
        "C " + p["stage"] + ": missing ID retains hold and finite recovery deadline",
        "C " + p["stage"] + ": bound synthetic lookup rejects wrong binding/amount",
        "C " + p["stage"] + ": expiry/failure keeps unknown fees; no new dispatch",
        "C " + p["stage"] + ": original daily/global costs settled exactly once",
    ]
