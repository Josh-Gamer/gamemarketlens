"""Real PostgreSQL empty-poll isolation and atomic claim rollback checks."""

from uuid import UUID, uuid4

from sqlalchemy import text

from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_schema_cases import rejected


def verify_claim_poll(resources, *, pending, worker=None):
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
            statement = "SELECT gmi.claim_product_job(:worker)"
            if pending:
                # An actual candidate still needs atomic authority. A timeout
                # rolls back without a lease, event, fee or dispatch permission.
                rejected(c, statement, dict(worker=uuid4()), "55P03")
            else:
                assert c.scalar(text(statement), dict(worker=uuid4())) is None
            if worker is not None:
                rejected(c, statement, dict(worker=worker), "P0001")
        blocker.rollback()
    assert snapshot_data(admin) == before


def verify_fee_idle(resources):
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as blocker:
        blocker.exec_driver_sql(
            "SELECT singleton FROM gmi.research_cost_control FOR UPDATE"
        )
        for enabled in (False, True):
            # Rollback-only control fixture; never grants a live provider path.
            with admin.connect() as c:
                c.execute(
                    text("UPDATE gmi.model_recovery_control SET enabled=:enabled"),
                    dict(enabled=enabled),
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
                c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                statement = "SELECT gmi.claim_model_recovery(:lease)"
                assert c.scalar(text(statement), dict(lease=uuid4())) is None
                for invalid in (None, UUID(int=0)):
                    if enabled:
                        rejected(c, statement, dict(lease=invalid), "P0001")
                    else:
                        assert c.scalar(text(statement), dict(lease=invalid)) is None
                c.rollback()
        blocker.rollback()
    assert snapshot_data(admin) == before
    return [
        "empty fee recovery avoids the control lock with lookup disabled or enabled",
        "empty enabled recovery preserves invalid lease rejection without writes",
    ]
