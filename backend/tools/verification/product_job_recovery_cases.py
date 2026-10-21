"""Real-clock orphan fencing and unused retry, with no provider dispatch."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import (
    ADMIT,
    CANCEL,
    CLAIM,
    CONTEXT,
    RENEW,
)
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_recovery_lock_cases import (
    verify_idle,
    verify_renewal,
)
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_terminal_cases import JOURNAL

RECONCILE = "SELECT gmi.reconcile_product_jobs()"
ROW = (
    "SELECT to_jsonb(j) FROM gmi.product_jobs j "
    "WHERE owner_user_id=:owner AND request_id=:request"
)


def configure(runtime, **changes):
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(
                    dict(control, revision=control["revision"] + 1) | changes
                ),
            ),
        )


def verify_settlement(connection, args):
    """Real existing maintenance closes proven-unused orphan work atomically."""
    connection.exec_driver_sql("RESET ROLE")
    initial = connection.scalar(text(ROW), args)
    journal = connection.scalar(text(JOURNAL), args)
    attempt = ProductAttempt.model_validate_json(json.dumps(journal))
    assert initial["state"] == "recovering" and initial["worker_id"] is None
    assert not attempt.dispatched and all(s.state == "planned" for s in attempt.stages)
    assert not connection.scalar(text("SELECT enabled FROM gmi.model_recovery_control"))
    now = connection.scalar(text("SELECT clock_timestamp()"))
    assert now < attempt.expires_at
    daily = text(
        "SELECT usage FROM gmi.daily_product_days "
        "WHERE owner_user_id=:owner AND day=:day"
    )
    values = args | dict(day=attempt.window.day, lease=uuid4())
    usage_before = connection.scalar(daily, values)
    maintenance = "SELECT gmi.claim_model_recovery(:lease)"
    # A late terminal-event failure must undo the preceding usage and journal
    # changes; no relaxed guard or mocked fee reconciliation is used.
    point = connection.begin_nested()
    connection.exec_driver_sql(
        "ALTER TABLE gmi.product_job_events ADD CONSTRAINT queue_close_fault "
        "CHECK(action NOT IN ('failed','cancelled')) NOT VALID"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    rejected(connection, maintenance, values, "23514")
    connection.exec_driver_sql("RESET ROLE")
    assert connection.scalar(text(ROW), args) == initial
    assert connection.scalar(text(JOURNAL), args) == journal
    assert connection.scalar(daily, values) == usage_before
    point.rollback()
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    rejected(connection, "SELECT gmi.reap_daily_products(NULL)", {}, "42501")
    context = connection.execute(text(CONTEXT)).one()
    assert connection.scalar(text(maintenance), values) is None
    assert connection.execute(text(CONTEXT)).one() == context
    connection.exec_driver_sql("RESET ROLE")
    final = connection.scalar(text(ROW), args)
    closed = ProductAttempt.model_validate_json(
        json.dumps(connection.scalar(text(JOURNAL), args))
    )
    assert closed.closed_at is not None and closed.closed_at < attempt.expires_at
    assert closed == attempt.fail_after_fencing(closed.closed_at)
    assert final["state"] == (
        "cancelled" if initial["cancellation_requested_at"] is not None else "failed"
    )
    assert final["execution_deadline"] == initial["execution_deadline"]
    assert final["wait_deadline"] == initial["wait_deadline"]
    assert final["fence"] == initial["fence"] and final["closed_at"] is not None
    assert all(
        final[k] is None
        for k in ("command_content", "quote_content", "credential_digest", "worker_id")
    )
    before = DailyUsage.model_validate_json(json.dumps(usage_before))
    after = DailyUsage.model_validate_json(json.dumps(connection.scalar(daily, values)))
    assert after.paid_attempts == before.paid_attempts
    assert after.successful_reports == before.successful_reports
    assert after.spent_units == before.spent_units
    assert after.held_units == before.held_units - attempt.held_units
    assert after.reserved_attempts == before.reserved_attempts - 1
    assert after.reserved_reports == before.reserved_reports - int(
        attempt.kind == "report"
    )
    assert connection.scalars(
        text(
            "SELECT action FROM gmi.daily_product_events "
            "WHERE owner_user_id=:owner AND attempt_id=:request ORDER BY revision"
        ),
        args,
    ).all() == ["reserve", "fence"]
    stable = connection.scalar(daily, values)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    assert connection.scalar(text(maintenance), values | dict(lease=uuid4())) is None
    connection.exec_driver_sql("RESET ROLE")
    assert connection.scalar(text(ROW), args) == final
    assert connection.scalar(daily, values) == stable


def verify_started(resources, proof, args):
    """Observe the real start's original lease expire; never shorten it."""
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as c:
        old = c.scalar(text(ROW), args)
        remaining = c.scalar(
            text(
                "SELECT greatest(0,extract(epoch FROM "
                "lease_expires_at-clock_timestamp())) FROM gmi.product_jobs "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            args,
        )
        assert remaining is not None and 0 <= remaining <= 30
        c.execute(text("SELECT pg_sleep(:wait)"), dict(wait=float(remaining) + 0.05))
    # Recovery is allowed without the vanished worker's authentication context.
    # This transaction rolls back so the independent reauthorization case remains.
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        context = c.execute(text(CONTEXT)).one()
        # Lease expiry alone is not a closed journal. The queue must fence first.
        assert (
            c.scalar(
                text("SELECT gmi.claim_model_recovery(:lease)"), dict(lease=uuid4())
            )
            is None
        )
        assert c.execute(text(CONTEXT)).one() == context
        assert c.scalar(text(RECONCILE)) >= 1
        assert c.execute(text(CONTEXT)).one() == context
        assert c.scalar(text(RENEW), args) is None
        assert c.scalar(text(RECONCILE)) == 0
        c.exec_driver_sql("RESET ROLE")
        recovered = c.scalar(text(ROW), args)
        assert recovered["state"] == "recovering"
        assert recovered["fence"] == old["fence"] + 1
        for field in (
            "request_id",
            "command_content",
            "quote_content",
            "reserved_units",
            "accepted_at",
            "wait_deadline",
            "execution_started_at",
            "execution_deadline",
        ):
            assert recovered[field] == old[field], field
        assert recovered["closed_at"] is None
        assert recovered["worker_id"] is None
        assert not recovered["reservation_pending"]
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:request "
                    "AND action='recovering' AND reason='lease_expired'"
                ),
                args,
            )
            == 1
        )
        verify_settlement(c, args)
        c.rollback()
    assert snapshot_data(admin) == before
    return [
        "fenced unused orphan closes through existing maintenance before its deadline",
        "early closure rolls back atomically on a late event failure",
        "maintenance releases unused holds without attempts, success or new rights",
        "real started lease expiry fences the former worker into recovery",
        "started orphan preserves clocks, plan and accounting without blind restart",
    ]


def verify(resources, proofs, parameters):
    admin, runtime, *_ = resources
    proof = proofs[3]
    configure(runtime, accepting=True, claiming=True, lease_seconds=1, recovery_batch=1)
    # Earlier fixtures intentionally include aged rows. Drain through the real
    # bounded command, without deleting them or altering accepted timestamps.
    for _ in range(10):
        with runtime.authenticated_engine.begin() as c:
            changed = c.scalar(text(RECONCILE))
            assert changed in (0, 1)
        if not changed:
            break
    else:
        raise AssertionError("Fixture recovery did not converge within ten batches.")
    lock_results = verify_idle(resources)
    lock_results.extend(verify_renewal(resources, proof, parameters, configure))
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, RECONCILE, {}, "42501")
    baseline = snapshot_data(admin)
    p, _ = parameters(proof)
    with transaction(runtime, proof) as s:
        accepted = s.scalar(text(ADMIT), p)["job"]
    with runtime.authenticated_engine.begin() as c:
        lease = c.scalar(text(CLAIM), dict(worker=uuid4()))
    assert lease["request_id"] == str(p["request"])
    binding = dict(p, worker=lease["worker_id"], fence=lease["fence"])
    with admin.connect() as c:
        c.exec_driver_sql("SELECT pg_sleep(1.1)")
    before_recovery = snapshot_data(admin)
    # A stricter append-only-event constraint proves a late error undoes the
    # preceding job transition. It does not weaken or disable production guards.
    with admin.connect() as c:
        c.exec_driver_sql(
            "ALTER TABLE gmi.product_job_events ADD CONSTRAINT queue_recovery_fault "
            "CHECK(action<>'requeued') NOT VALID"
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        rejected(c, RECONCILE, {}, "23514")
        c.rollback()
    assert snapshot_data(admin) == before_recovery
    barrier = Barrier(2)

    def recover(_):
        with runtime.authenticated_engine.begin() as c:
            context = c.execute(text(CONTEXT)).one()
            barrier.wait(timeout=10)
            result = c.scalar(text(RECONCILE))
            assert c.execute(text(CONTEXT)).one() == context
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(recover, range(2))) == [0, 1]
    with transaction(runtime, proof) as s:
        resumed = s.scalar(text("SELECT gmi.read_product_job(:owner,:request)"), p)
        assert resumed["state"] == "queued"
        assert resumed["wait_deadline"] == accepted["wait_deadline"]
        assert resumed["execution_started_at"] is None
        holds = s.scalar(text("SELECT gmi.read_product_job_holds(:owner)"), p)
        assert len(holds) == 1
    with runtime.authenticated_engine.begin() as c:
        assert c.scalar(text(RENEW), binding) is None
        replacement = c.scalar(text(CLAIM), dict(worker=uuid4()))
        assert replacement["request_id"] == lease["request_id"]
        assert replacement["fence"] == lease["fence"] + 2
        assert replacement["command_hex"] == lease["command_hex"]
        assert replacement["quote_hex"] == lease["quote_hex"]
    with transaction(runtime, proof) as s:
        assert s.scalar(text(CANCEL), p)["state"] == "cancelled"
    # Expired claims with a revoked session pause; lost eligibility terminates
    # unused work. Both mutations and outcomes are rollback-only fixtures.
    for denied, expected in (("session", "awaiting_auth"), ("eligibility", "failed")):
        p, _ = parameters(proof)
        with transaction(runtime, proof) as s:
            accepted = s.scalar(text(ADMIT), p)["job"]
        with runtime.authenticated_engine.begin() as c:
            assert c.scalar(text(CLAIM), dict(worker=uuid4()))["request_id"] == str(
                p["request"]
            )
        with admin.connect() as c:
            c.exec_driver_sql("SELECT pg_sleep(1.1)")
            if denied == "session":
                c.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp() WHERE session_id=:session"
                    ),
                    dict(session=proof.session),
                )
            else:
                c.execute(
                    text(
                        "UPDATE gmi.research_cost_owners SET eligible=false "
                        "WHERE owner_user_id=:owner"
                    ),
                    p,
                )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert c.scalar(text(RECONCILE)) == 1
            assert c.scalar(text(RECONCILE)) == 0
            c.exec_driver_sql("RESET ROLE")
            row = c.scalar(text(ROW), p)
            assert row["state"] == expected
            assert row["wait_deadline"] == accepted["wait_deadline"]
            assert row["execution_started_at"] is None
            assert row["reservation_pending"] == (denied == "session")
            assert (row["command_content"] is None) == (denied != "session")
            c.rollback()
        with transaction(runtime, proof) as s:
            assert s.scalar(text(CANCEL), p)["state"] == "cancelled"
    configure(runtime, wait_seconds=1, claiming=False)
    p, _ = parameters(proof)
    with transaction(runtime, proof) as s:
        assert s.scalar(text(ADMIT), p)["accepted"]
    configure(runtime, accepting=False)
    with admin.connect() as c:
        c.exec_driver_sql("SELECT pg_sleep(1.1)")
    with runtime.authenticated_engine.begin() as c:
        assert c.scalar(text(RECONCILE)) == 1
        assert c.scalar(text(RECONCILE)) == 0
    with admin.connect() as c:
        row = c.scalar(text(ROW), p)
        assert row["state"] == "expired" and not row["reservation_pending"]
        assert row["execution_started_at"] is None
        assert all(
            row[key] is None
            for key in ("command_content", "quote_content", "credential_digest")
        )
    after = snapshot_data(admin)
    assert all(
        after[k] == v
        for k, v in baseline.items()
        if k not in {"product_jobs", "product_job_events", "product_queue_control"}
    )
    return lock_results + [
        "recovery is restricted, bounded and idempotent across simultaneous callers",
        "late recovery event failure atomically rolls back the job transition",
        "unused orphan requeues once with identical input, original wait and one hold",
        "replacement claim advances fence and old worker renewal is refused",
        "expired orphan checks actual session revocation and research eligibility",
        "closed queue still expires unused waits and purges input without credentials",
        "unused recovery preserves prior plans, fees, slots, reports and daily usage",
    ]
