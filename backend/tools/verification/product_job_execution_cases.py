"""Native current-lease gates and cancelled/stale-worker rejection.

Only the root link below uses normal stage binding. Extra strategy/translation
links and worker transfers are rollback-only fixtures, not recovery acceptance.
"""

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import CANCEL
from tools.verification.product_job_schema_cases import rejected

GATE = (
    "SELECT gmi.daily_product_operation("
    ":owner,:request,:hash,'research',:operation,:bind)"
)
LEASE = (
    "SELECT set_config('app.product_job_worker',:worker,true),"
    "set_config('app.product_job_fence',:fence,true)"
)
REQUIRE = "SELECT gmi.require_product_job_execution(:owner,:request,:fresh)"
APPLICATION = "SELECT gmi.require_product_job_application_write(:owner,:request)"
DAILY_WRITE = (
    "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
    "updated_at=clock_timestamp() WHERE owner_user_id=:owner "
    "AND attempt_id=:request RETURNING revision"
)
MUTATIONS = (
    DAILY_WRITE,
    GATE,
    "SELECT gmi.model_queue_command(:owner,'research',:operation,'enter')",
    "SELECT gmi.model_queue_command(:owner,'research',:operation,'claim')",
    "SELECT gmi.model_queue_command(:owner,'research',:operation,'cancel')",
    "SELECT gmi.research_cost_command("
    ":owner,:operation,'dispatch','extraction',NULL,NULL)",
    "SELECT gmi.research_cost_command(:owner,:operation,'settle','extraction',NULL,0)",
    "SELECT gmi.record_model_execution("
    ":owner,'research',:operation,'extraction','{}',NULL)",
    "SELECT gmi.record_bound_daily_product("
    ":owner,:request,:hash,'research',:operation,'extraction',NULL,0)",
    "SELECT gmi.strategy_command("
    ":owner,'report-000000000000',:strategy,'complete',NULL,NULL,NULL,NULL,NULL,NULL,NULL)",
    "SELECT gmi.strategy_command("
    ":owner,'report-000000000000',:strategy,'settle','synthesis',NULL,NULL,NULL,NULL,0,NULL)",
    "SELECT gmi.report_translation_command("
    ":owner,'report-000000000000',:translation,'complete',NULL,NULL,NULL,NULL,NULL)",
    "SELECT gmi.report_translation_version_command("
    ":owner,'report-000000000000',:translation,'settle',NULL,NULL,NULL,0,NULL,'zh-CN',NULL)",
)


def denied(session, statement, args):
    savepoint = session.begin_nested()
    try:
        session.execute(text(statement), args)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert "Product job execution lease unavailable." in str(error.orig)
        savepoint.rollback()
    else:
        savepoint.rollback()
        raise AssertionError("A stale product executor crossed a mutation boundary.")


def verify(resources, proof, start, request_hash):
    admin, runtime, *_ = resources
    args = start | dict(
        hash=request_hash,
        operation=uuid4(),
        strategy=uuid4(),
        translation=uuid4(),
        bind=True,
        fresh=True,
    )
    before = snapshot_data(admin)
    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            assert not c.scalar(
                text(
                    "SELECT pg_has_role(current_user,"
                    "'gmi_auth_function_owner','MEMBER')"
                )
            )
            rejected(
                c,
                APPLICATION,
                args,
                "P0001" if engine is runtime.authenticated_engine else "42501",
            )
            rejected(c, REQUIRE, args, "42501")
            rejected(
                c,
                "SELECT gmi.require_product_job_operation("
                ":owner,'research',:operation,true)",
                args,
                "42501",
            )
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            denied(s, GATE, args)
            denied(s, DAILY_WRITE, args)
            for worker, fence in (
                (uuid4(), start["fence"]),
                (start["worker"], start["fence"] + 1),
            ):
                s.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                denied(s, GATE, args)
                denied(s, DAILY_WRITE, args)
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            assert s.scalar(text(GATE), args)
            assert s.scalar(text(GATE), args | dict(bind=False))
            assert s.scalar(text(APPLICATION), args)
            assert s.scalar(text(DAILY_WRITE), args) == 2
            # Admission of a second unlinked operation is blocked by the live job.
            rejected(
                s,
                "SELECT gmi.model_queue_command(:owner,'research',:operation,'enter')",
                args | dict(operation=uuid4()),
                "P0001",
            )
        c.exec_driver_sql("RESET ROLE")
        # Valid FK links exercise the other command gates without fabricating
        # model fee receipts or claiming normal translation/strategy acceptance.
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        for kind, key in (("strategy", "strategy"), ("translation", "translation")):
            c.execute(
                text(
                    "INSERT INTO gmi.daily_product_operations("
                    "owner_user_id,attempt_id,kind,operation_id) "
                    "VALUES(:owner,:request,:kind,:operation)"
                ),
                args | dict(kind=kind, operation=args[key]),
            )
        assert c.scalar(text(REQUIRE), args)
        # Existing exact-bound completion remains distinct from fresh dispatch:
        # an actual rollback-only logout cannot grant another stage.
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:session"
            ),
            dict(session=proof.session),
        )
        rejected(c, REQUIRE, args, "P0001")
        assert c.scalar(text(REQUIRE), args | dict(fresh=False))
        # Role-level fixture only: existing restricted recovery owners can still
        # mutate the journal after logout. Application callers cannot assume it.
        assert c.scalar(text(DAILY_WRITE), args) == 3
        c.rollback()
    assert snapshot_data(admin) == before

    # Each boundary must reject the old worker after a real cancellation.
    # This transaction is rolled back to preserve the independent start fixture.
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            assert s.scalar(text(GATE), args)
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for kind, key in (("strategy", "strategy"), ("translation", "translation")):
                c.execute(
                    text(
                        "INSERT INTO gmi.daily_product_operations("
                        "owner_user_id,attempt_id,kind,operation_id) "
                        "VALUES(:owner,:request,:kind,:operation)"
                    ),
                    args | dict(kind=kind, operation=args[key]),
                )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            cancelled = s.scalar(text(CANCEL), args)
            assert cancelled["state"] == "recovering"
            for statement in MUTATIONS:
                denied(s, statement, args | dict(bind=False))
        c.rollback()
    assert snapshot_data(admin) == before

    # Worker replacement uses real table guards, but is an explicit fixture
    # until the recovery dispatcher is implemented.
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(
                text(
                    "UPDATE gmi.product_jobs SET revision=revision+1,"
                    "state='recovering',fence=fence+1,worker_id=NULL,"
                    "claimed_at=NULL,lease_expires_at=NULL "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                args,
            )
            new_worker = uuid4()
            c.execute(
                text(
                    "UPDATE gmi.product_jobs SET revision=revision+1,"
                    "state='processing',"
                    "fence=fence+1,worker_id=:next_worker,claimed_at=clock_timestamp(),"
                    "lease_expires_at=clock_timestamp()+interval '1 second' "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                args | dict(next_worker=new_worker),
            )
            denied(c, REQUIRE, args)
            s.execute(
                text(LEASE),
                dict(worker=str(new_worker), fence=str(start["fence"] + 2)),
            )
            assert c.scalar(text(REQUIRE), args)
            # Real database time, bounded to this offline fixture; no fake clock.
            c.exec_driver_sql("SELECT pg_sleep(1.1)")
            denied(c, REQUIRE, args)
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            denied(c, DAILY_WRITE, args)
        c.rollback()
    assert snapshot_data(admin) == before
    # No invocation, success, fee, slot or report was generated by these checks.
    return [
        "private execution helpers deny all runtime principals direct access",
        "normal root stage bind requires the current worker and fence",
        "unlinked operations cannot bypass an accepted product job",
        "logout blocks fresh execution; current-lease bound completion stays separate",
        "actual cancellation rejects thirteen mutation calls, including journal writes",
        "direct journal writes require current owner proof and execution lease",
        "runtime cannot assume recovery owner; restricted journal rights remain",
        "worker-transfer fixture rejects old fence and accepts only the new lease",
        "actual database-time lease expiry refuses the replacement worker",
        "all fence cases roll back without fee, slot, report or usage changes",
    ]
