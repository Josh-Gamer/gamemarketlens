"""Actual restricted concurrent claims and lease guards; no provider calls."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text

from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_lock_cases import verify_claim_poll
from tools.verification.product_job_endpoint_cases import (
    CONFIGURE,
    CONTROL,
)
from tools.verification.product_job_schema_cases import rejected

CLAIM = "SELECT gmi.claim_product_job(:worker)"
RENEW = "SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"
CANCEL = "SELECT gmi.cancel_product_job(:owner,:request)"
ADMIT = "SELECT gmi.admit_product_job(:owner,:request,:hash,:command,:quote)"
CONTEXT = (
    "SELECT NULLIF(current_setting('app.current_user_id',true),''),"
    "NULLIF(current_setting('app.password_session_id',true),''),"
    "NULLIF(current_setting('app.password_credential_digest',true),''),"
    "NULLIF(current_setting('app.password_policy_version',true),''),"
    "NULLIF(current_setting('app.password_deadline',true),'')"
)


def renewal_isolation(resources, binding, proof, other_owner):
    """Real row locks: unrelated cost/config work cannot starve a heartbeat."""
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as blocker:
        blocker.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
        blocker.exec_driver_sql(
            "SELECT singleton FROM gmi.research_cost_control FOR UPDATE"
        )
        blocker.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
            dict(owner=other_owner),
        )
        # A heartbeat uses the previous committed configuration while this
        # candidate is unpublished. No queue-row lock is needed after the owner.
        committed_seconds = blocker.scalar(
            text("SELECT lease_seconds FROM gmi.product_queue_control")
        )
        blocker.exec_driver_sql(
            "UPDATE gmi.product_queue_control SET lease_seconds=300"
        )
        with runtime.authenticated_engine.begin() as c:
            c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            started = c.scalar(text("SELECT clock_timestamp()"))
            renewed = c.scalar(text(RENEW), binding)
            finished = c.scalar(text("SELECT clock_timestamp()"))
            assert renewed is not None
            expiry = datetime.fromisoformat(renewed["expires_at"])
            assert started.timestamp() + committed_seconds <= expiry.timestamp()
            assert expiry.timestamp() <= finished.timestamp() + committed_seconds
        blocker.rollback()
    after = snapshot_data(admin)
    assert all(after[k] == value for k, value in before.items() if k != "product_jobs")

    # These locks still protect the exact owner, session and security policy.
    # They must not be traded away to improve the unrelated-owner benchmark.
    blockers = (
        ("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE", binding),
        (
            "SELECT session_id FROM gmi.application_sessions "
            "WHERE session_id=:session FOR UPDATE",
            dict(session=proof.session),
        ),
        ("SELECT pg_advisory_xact_lock(18417,1)", {}),
    )
    for statement, parameters in blockers:
        with admin.connect() as blocker:
            blocker.execute(text(statement), parameters)
            with runtime.authenticated_engine.begin() as c:
                c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
                c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                rejected(c, RENEW, binding, "55P03")
            blocker.rollback()
    assert snapshot_data(admin) == after
    with admin.connect() as c:
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:session"
            ),
            dict(session=proof.session),
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert c.scalar(text(RENEW), binding) is None
        c.rollback()
    assert snapshot_data(admin) == after


def verify(resources, proofs, parameters):
    admin, runtime, *_ = resources

    def configure(**changes):
        with runtime.operator_engine.begin() as c:
            control = c.scalar(text(CONTROL), dict(request=uuid4()))
            updated = dict(control, revision=control["revision"] + 1) | changes
            c.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=control["revision"],
                    value=json.dumps(updated),
                ),
            )

    configure(
        accepting=True,
        claiming=False,
        maximum_nonterminal=20,
        maximum_progress=2,
        accepted_per_minute=100,
        accepted_per_owner_minute=100,
    )
    requests = []
    for proof in proofs[2:5]:
        p, _ = parameters(proof)
        with transaction(runtime, proof) as s:
            assert s.scalar(text(ADMIT), p)["accepted"]
        requests.append(p)
    baseline = snapshot_data(admin)
    with runtime.authenticated_engine.begin() as c:
        assert c.scalar(text(CLAIM), dict(worker=uuid4())) is None
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, CLAIM, dict(worker=uuid4()), "42501")
            rejected(
                c,
                RENEW,
                dict(owner=proofs[2].owner, request=uuid4(), worker=uuid4(), fence=1),
                "42501",
            )
    configure(claiming=True)
    verify_claim_poll(resources, pending=True)
    barrier = Barrier(3)

    def claim(_):
        with runtime.authenticated_engine.begin() as c:
            before = c.execute(text(CONTEXT)).one()
            barrier.wait(timeout=10)
            value = c.scalar(text(CLAIM), dict(worker=uuid4()))
            assert c.execute(text(CONTEXT)).one() == before
            return value

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(claim, range(3)))
    leases = [r for r in results if r is not None]
    assert len(leases) == 2
    assert {r["request_id"] for r in leases} == {
        str(p["request"]) for p in requests[:2]
    }
    after = snapshot_data(admin)
    for name, rows in baseline.items():
        if name not in {"product_jobs", "product_job_events", "product_queue_control"}:
            assert after[name] == rows, name
    with admin.connect() as c:
        assert (
            c.scalar(
                text("SELECT count(*) FROM gmi.product_jobs WHERE state='processing'")
            )
            == 2
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_jobs "
                    "WHERE state='processing' AND execution_started_at IS NOT NULL"
                )
            )
            == 0
        )
    first = next(r for r in leases if r["owner_user_id"] == str(proofs[2].owner))
    verify_claim_poll(resources, pending=False, worker=first["worker_id"])
    assert requests[0]["command"] == bytes.fromhex(first["command_hex"])
    assert bytes.fromhex(first["quote_hex"]) == requests[0]["quote"]
    binding = dict(
        owner=first["owner_user_id"],
        request=first["request_id"],
        worker=first["worker_id"],
        fence=first["fence"],
    )
    with runtime.authenticated_engine.begin() as c:
        renewed = c.scalar(text(RENEW), binding)
        assert renewed["fence"] == first["fence"]
        assert renewed["claimed_at"] == first["claimed_at"]
        for wrong in (
            dict(owner=proofs[4].owner),
            dict(worker=uuid4()),
            dict(fence=first["fence"] + 1),
        ):
            assert c.scalar(text(RENEW), binding | wrong) is None
        rejected(c, CLAIM, dict(worker=first["worker_id"]), "P0001")
    with admin.connect() as c:
        assert (
            c.scalar(
                text("SELECT count(*) FROM gmi.product_job_events WHERE request_id=:r"),
                dict(r=first["request_id"]),
            )
            == 2
        )
    renewal_isolation(resources, binding, proofs[2], proofs[4].owner)
    with transaction(runtime, proofs[2]) as s:
        cancelled = s.scalar(text(CANCEL), requests[0])
        assert cancelled["state"] == "cancelled"
        assert cancelled["execution_started_at"] is None
    with runtime.authenticated_engine.begin() as c:
        assert c.scalar(text(RENEW), binding) is None
        last = c.scalar(text(CLAIM), dict(worker=uuid4()))
        assert last["request_id"] == str(requests[2]["request"])
    for proof, p in zip(proofs[3:5], requests[1:], strict=True):
        with transaction(runtime, proof) as s:
            assert s.scalar(text(CANCEL), p)["state"] == "cancelled"

    # Actual revocation is a rollback-only fixture mutation. Session-update
    # protections remain intact; no idle deadline is rewritten or clock patched.
    pending, _ = parameters(proofs[2])
    with transaction(runtime, proofs[2]) as s:
        original = s.scalar(text(ADMIT), pending)["job"]
    before_auth_check = snapshot_data(admin)
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.scalar(
            text(
                "SELECT gmi.product_job_authorization_state(j,true)='authorized' "
                "FROM gmi.product_jobs j "
                "WHERE j.owner_user_id=:owner AND j.request_id=:request"
            ),
            pending,
        )
        assert not c.scalar(
            text(
                "SELECT gmi.product_job_authorization_state(jsonb_populate_record("
                "NULL::gmi.product_jobs,to_jsonb(j)||"
                "jsonb_build_object('execution_seconds',14400)),true)='authorized' "
                "FROM gmi.product_jobs j WHERE j.owner_user_id=:owner "
                "AND j.request_id=:request"
            ),
            pending,
        )
        c.rollback()
    with admin.connect() as c:
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:s"
            ),
            dict(s=proofs[2].session),
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert c.scalar(text(CLAIM), dict(worker=uuid4())) is None
        c.exec_driver_sql("RESET ROLE")
        row = c.execute(
            text(
                "SELECT state,wait_deadline,reservation_pending,execution_started_at "
                "FROM gmi.product_jobs WHERE owner_user_id=:owner "
                "AND request_id=:request"
            ),
            pending,
        ).one()
        assert row[0] == "awaiting_auth" and row[2] and row[3] is None
        assert row[1] == datetime.fromisoformat(original["wait_deadline"])
        c.rollback()
    assert snapshot_data(admin) == before_auth_check
    with transaction(runtime, proofs[2]) as s:
        s.scalar(text(CANCEL), pending)
    verify_claim_poll(resources, pending=False)
    configure(claiming=False, accepting=False)
    final = snapshot_data(admin)
    assert all(
        final[k] == v
        for k, v in baseline.items()
        if k not in {"product_jobs", "product_job_events", "product_queue_control"}
    )
    return [
        "eligible claim lock timeout preserves all state before later single claiming",
        "full/empty polls avoid global locks while rejecting existing worker reuse",
        "concurrent restricted claims preserve FIFO and two progress slots",
        "claim returns only selected input and restores caller authentication context",
        "renewal keeps the original fence/clock; wrong owner/worker/fence are refused",
        "unrelated cost, configuration and owner locks do not block renewal",
        "renewal retains owner/session/policy locking and revoked-session refusal",
        "pending cancellation fences the claim; later queued work takes the free slot",
        "revoked session pauses the same job without resetting wait or fees",
        "stored session time must cover execution; helper never renews that time",
        "claims and renewals preserve all prior sessions, charges and reports",
    ]
