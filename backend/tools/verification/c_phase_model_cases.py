"""Rollback-only fresh-model phase gates; no model or source is contacted."""

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import product_job_phase_model as model_phase
from tools.verification.product_job_execution_cases import GATE, LEASE

CALL = text("SELECT gmi.require_product_job_model_phase(:owner,:request,:kind)")
LINKED = text(
    "SELECT gmi.require_product_job_operation(:owner,'research',:operation,:fresh)"
)


def refused(c, statement, parameters, message):
    try:
        with c.begin_nested():
            c.execute(statement, parameters)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001" and message in str(error.orig)
    else:
        raise AssertionError("Invalid fresh model phase was accepted")


def before_root(c, p):
    with c.begin_nested() as point:
        c.execute(text(LEASE), dict(worker=str(p["worker"]), fence=str(p["fence"])))
        assert c.scalar(CALL, p | dict(kind="research"))
        for kind in ("news", "strategy", "translation", "competition_collection"):
            refused(c, CALL, p | dict(kind=kind), "not current")
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                refused(c, CALL, p | dict(kind="research"), "execution lease")
                stale.rollback()
        operation = uuid4()
        params = p | dict(operation=operation, bind=True)
        assert c.scalar(text(GATE), params)
        assert c.scalar(LINKED, params | dict(fresh=True))
        # Fault-injected clock isolates expiry without altering the stored job,
        # proof, inventory or any session. This is not natural wall-clock expiry.
        with c.begin_nested() as expired:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            definition = model_phase.REQUIRE.replace(
                "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1
            )
            anchor = "    stamp:=clock_timestamp();"
            assert definition.count(anchor) == 1
            c.execute(
                text(
                    definition.replace(
                        anchor,
                        "    stamp:=(value#>>'{current,deadline_at}')::timestamptz;",
                        1,
                    )
                )
            )
            refused(c, LINKED, params | dict(fresh=True), "budget exhausted")
            refused(c, text(GATE), params | dict(bind=False), "budget exhausted")
            refused(
                c,
                text(
                    "SELECT gmi.model_queue_command("
                    ":owner,'research',:operation,'enter')"
                ),
                params,
                "budget exhausted",
            )
            refused(
                c,
                text(
                    "SELECT gmi.research_cost_command("
                    ":owner,:operation,'dispatch','extraction',NULL,NULL)"
                ),
                params,
                "budget exhausted",
            )
            # Settlement retains the existing current-fence/fee authority; the
            # fresh-phase rule cannot erase or prevent observing actual costs.
            assert c.scalar(LINKED, params | dict(fresh=False))
            expired.rollback()
        assert c.scalar(LINKED, params | dict(fresh=True))
        point.rollback()
    return [
        "only current research phase admitted; later phase and stale worker rejected",
        "phase expiry blocks bind, queue and dispatch; settlement gate retained",
        "rollback restores fresh admission with unchanged journal, task and risk",
    ]


def after_root(c, p):
    operation = c.scalar(
        text(
            "SELECT operation_id FROM gmi.daily_product_operations "
            "WHERE owner_user_id=:owner AND attempt_id=:request AND kind='research'"
        ),
        p,
    )
    assert operation is not None
    params = p | dict(operation=operation)
    refused(c, LINKED, params | dict(fresh=True), "not current")
    assert c.scalar(LINKED, params | dict(fresh=False))
    return "after handoff root dispatch rejected; bound settlement gate retained"
