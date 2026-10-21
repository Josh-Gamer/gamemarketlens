"""Real PostgreSQL no-work isolation and a renewal/reconciliation race."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from queue import Queue
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text

from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import ADMIT, CANCEL, CLAIM, RENEW

RECONCILE = "SELECT gmi.reconcile_product_jobs()"


def verify_idle(resources):
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as blocker:
        blocker.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
        blocker.exec_driver_sql(
            "SELECT singleton FROM gmi.research_cost_control FOR UPDATE"
        )
        blocker.exec_driver_sql(
            "SELECT singleton FROM gmi.product_queue_control FOR UPDATE"
        )
        with runtime.authenticated_engine.begin() as c:
            c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            assert c.scalar(text(RECONCILE)) == 0
        blocker.rollback()
    assert snapshot_data(admin) == before
    return ["empty reconciliation does not wait for global, fee or queue-control locks"]


def verify_renewal(resources, proof, parameters, configure):
    admin, runtime, *_ = resources
    configure(runtime, lease_seconds=3)
    args, _ = parameters(proof)
    with transaction(runtime, proof) as s:
        assert s.scalar(text(ADMIT), args)["accepted"]
    with runtime.authenticated_engine.begin() as c:
        lease = c.scalar(text(CLAIM), dict(worker=uuid4()))
    assert lease["request_id"] == str(args["request"])
    binding = args | dict(worker=lease["worker_id"], fence=lease["fence"])
    # Use the real permitted renewal function, not an UPDATE of fixture clocks.
    configure(runtime, lease_seconds=30)
    before = snapshot_data(admin)
    ready = Queue(maxsize=1)

    def reconcile():
        with runtime.authenticated_engine.begin() as c:
            c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            ready.put(c.scalar(text("SELECT pg_backend_pid()")))
            return c.scalar(text(RECONCILE))

    with runtime.authenticated_engine.connect() as renewal:
        blocker_pid = renewal.scalar(text("SELECT pg_backend_pid()"))
        renewed = renewal.scalar(text(RENEW), binding)
        assert renewed is not None
        # The old, committed lease really expires while the renewed row remains
        # uncommitted. The reconciler must see that old candidate and block.
        with admin.connect() as probe:
            probe.execute(
                text(
                    "SELECT pg_sleep(greatest(0,extract(epoch FROM "
                    "CAST(:expiry AS timestamptz)-clock_timestamp()))+0.02)"
                ),
                dict(expiry=lease["expires_at"]),
            )
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(reconcile)
                pid = ready.get(timeout=5)
                observed = False
                until = monotonic() + 1
                while monotonic() < until:
                    if blocker_pid in probe.scalar(
                        text("SELECT pg_blocking_pids(:pid)"), dict(pid=pid)
                    ):
                        observed = True
                        break
                    sleep(0.005)
                assert observed, "The exact renewal blocker was not observed."
                renewal.commit()
                assert future.result(timeout=5) == 0
    with admin.connect() as c:
        current = c.execute(
            text(
                "SELECT fence,worker_id,lease_expires_at,state FROM gmi.product_jobs "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            args,
        ).one()
        assert current[0] == lease["fence"]
        assert str(current[1]) == lease["worker_id"]
        assert current[2] == datetime.fromisoformat(renewed["expires_at"])
        assert current[3] == "processing"
        assert current[2] > c.scalar(text("SELECT clock_timestamp()"))
    after = snapshot_data(admin)
    assert all(after[k] == v for k, v in before.items() if k != "product_jobs")
    with transaction(runtime, proof) as s:
        assert s.scalar(text(CANCEL), args)["state"] == "cancelled"
    configure(runtime, lease_seconds=1)
    return [
        "reconciliation observes a real expired snapshot blocked by renewal",
        "committed renewal retains the same worker/fence with no false recovery event",
        "renewal race preserves prior fees, usage, reports and dispatch evidence",
    ]
