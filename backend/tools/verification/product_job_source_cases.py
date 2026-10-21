"""Source-fence boundaries over rollback-only native SQL fixtures.

These checks do not collect content or prove a complete provider/recovery path.
A seeded running turn tests actual late cleanup; original source permissions,
parent checks and provider occupations are never disabled.
"""

from concurrent.futures import ThreadPoolExecutor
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
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_execution_cases import CANCEL, GATE, LEASE, denied
from tools.verification.product_job_schema_cases import rejected

SOURCE = "SELECT gmi.require_product_job_source(:owner,:operation,:family)"
TURN = (
    "SELECT gmi.source_turn_command(:owner,:turn,:operation,'igdb',"
    "'report','igdb',:action,120000)"
)
JOINT = (
    "SELECT gmi.joint_source_command(:owner,:operation,:action,:manifest,:scope,"
    "NULL,NULL,NULL,NULL,NULL)"
)
DISPATCH = (
    "SELECT gmi.source_dispatch_guard("
    ":owner,:operation,'igdb','report','igdb',:cleanup)"
)


def fails_with(session, statement, args, message):
    point = session.begin_nested()
    try:
        session.execute(text(statement), args)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert message in str(error.orig), str(error.orig)
        point.rollback()
    else:
        point.rollback()
        raise AssertionError("Source boundary accepted an invalid fixture.")


def verify(resources, proof, start, request_hash, stored, legacy_proof):
    admin, runtime, *_ = resources
    command = stored.command
    assert command.kind == "report"
    args = start | dict(
        hash=request_hash,
        bind=True,
        operation=uuid4(),
        turn=uuid4(),
        manifest=command.identity.manifest_id,
        scope=command.identity.scope.sha256,
        family="joint",
        action="admit",
        cleanup=False,
    )
    before = snapshot_data(admin)
    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, SOURCE, args, "42501")
            rejected(
                c,
                "SELECT gmi.require_product_job_lease(NULL::gmi.product_jobs,true)",
                {},
                "42501",
            )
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
            assert c.scalar(text(SOURCE), args)
            assert c.scalar(text(SOURCE), args | dict(family="report"))
            rejected(c, SOURCE, args | dict(family="discovery"), "P0001")
            # A bound competition run uses the strategy link of the same product.
            strategy = uuid4()
            c.execute(
                text(
                    "INSERT INTO gmi.daily_product_operations("
                    "owner_user_id,attempt_id,kind,operation_id) "
                    "VALUES(:owner,:request,'strategy',:operation)"
                ),
                args | dict(operation=strategy),
            )
            assert c.scalar(
                text(SOURCE), args | dict(operation=strategy, family="report")
            )
            fails_with(
                c,
                SOURCE,
                args | dict(operation=strategy),
                "Accepted product job requires a bound operation.",
            )
            fails_with(
                c,
                SOURCE,
                args | dict(operation=uuid4()),
                "Accepted product job requires a bound operation.",
            )
            s.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(start["fence"])))
            denied(c, SOURCE, args)
            denied(c, SOURCE, args | dict(operation=strategy, family="report"))
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            # This isolated running turn has no actual provider invocation.
            c.execute(
                text(
                    "INSERT INTO gmi.source_turns("
                    "request_id,owner_user_id,operation_id,"
                    "purpose,provider,step,session_id,credential_digest,session_policy,"
                    "state,arrived_at,parent_deadline,wait_until,service_seconds,"
                    "granted_at,lease_until) SELECT :turn,:owner,:operation,"
                    "'report','igdb','igdb',session_id,credential_digest,session_policy,"
                    "'running',now(),now()+interval '120 seconds',"
                    "now()+interval '90 seconds',24,now(),now()+interval '24 seconds' "
                    "FROM gmi.product_jobs WHERE owner_user_id=:owner "
                    "AND request_id=:request"
                ),
                args,
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")

            # The source hook must not add a shared fee lock to another owner.
            def legacy_source():
                with transaction(runtime, legacy_proof) as other:
                    other.execute(text("SET LOCAL statement_timeout='2s'"))
                    fails_with(
                        other,
                        TURN,
                        args
                        | dict(
                            owner=legacy_proof.owner,
                            operation=uuid4(),
                            turn=uuid4(),
                            action="enter",
                        ),
                        "Source parent unavailable.",
                    )

            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(legacy_source).result(timeout=10)
            # A valid lease is not a source license: the original missing-parent
            # guard still refuses this synthetic operation before any source work.
            fails_with(
                s,
                TURN,
                args | dict(turn=uuid4(), action="enter"),
                "Source parent unavailable.",
            )
            assert s.scalar(text(CANCEL), args)["state"] == "recovering"
            for action in ("admit", "renew", "source", "permit", "model", "publish"):
                denied(s, JOINT, args | dict(action=action))
            for action in ("enter", "claim"):
                denied(s, TURN, args | dict(action=action))
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            denied(c, DISPATCH, args)
            # A cleanup flag does not grant permission: the original turn/proof
            # guard must still reject an unbound cleanup request.
            fails_with(
                c,
                DISPATCH,
                args | dict(cleanup=True),
                "Source dispatch turn unavailable.",
            )
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                    "WHERE session_id=:session"
                ),
                dict(session=proof.session),
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert s.scalar(text(TURN), args | dict(action="finish")) == {
                "outcome": "closed"
            }
            assert s.scalar(text(TURN), args | dict(action="finish")) == {
                "outcome": "closed"
            }
            assert s.scalar(
                text(TURN), args | dict(action="finish", operation=uuid4())
            ) == {"outcome": "authentication_required"}
        c.exec_driver_sql("RESET ROLE")
        assert (
            c.scalar(
                text("SELECT state FROM gmi.source_turns WHERE request_id=:turn"), args
            )
            == "finished"
        )
        c.rollback()
    assert snapshot_data(admin) == before
    return [
        "private source and shared lease helpers deny direct runtime access",
        "joint and competition source gates require their original product link",
        "wrong worker cannot use either bound source family",
        "source path preserves other-owner progress under the shared fee lock",
        "valid job lease does not bypass the existing source-parent guard",
        "cancellation fences six joint actions, queue enter/claim and dispatch",
        "cleanup retains original source proof; logout permits exact turn finish",
        "late turn finish is idempotent and all source fixtures roll back",
    ]
