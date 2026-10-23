"""Isolated C source admission and immutable operation binding, no provider IO."""

from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql import (
    product_job_phase_source as source_phase,
)
from tools.verification.c_phase_model_cases import refused
from tools.verification.product_job_execution_cases import LEASE

BIND = text(
    "SELECT gmi.bind_product_job_collection(:owner,:request,:hash,:operation,:bind)"
)
SOURCE = text("SELECT gmi.require_product_job_source(:owner,:operation,:family)")
LINK = text(
    "SELECT owner_user_id,attempt_id,kind,operation_id "
    "FROM gmi.daily_product_operations "
    "WHERE owner_user_id=:owner AND attempt_id=:request AND kind='strategy'"
)


def after_root(c, p, checkpoint):
    params = p | dict(operation=uuid4(), bind=True, family="report")
    assert c.execute(LINK, p).first() is None
    if checkpoint.current.phase != "competition_collection":
        refused(c, BIND, params, "not current")
        return ["no-B current news phase cannot create a competition operation"]
    with c.begin_nested() as point:
        refused(c, BIND, params | dict(bind=False), "binding unavailable")
        refused(c, BIND, params | dict(hash="0" * 64), "untouched source phase")
        assert c.scalar(BIND, params)
        link = c.execute(LINK, p).one()
        assert tuple(link) == (
            p["owner"],
            p["request"],
            "strategy",
            params["operation"],
        )
        assert c.scalar(BIND, params | dict(bind=False))
        refused(c, BIND, params, "already bound")
        refused(c, BIND, params | dict(operation=uuid4()), "already bound")
        assert c.scalar(SOURCE, params)
        refused(c, SOURCE, params | dict(family="joint"), "bound operation")
        refused(c, SOURCE, params | dict(operation=uuid4()), "bound operation")
        for statement in (
            "SELECT gmi.require_product_job_operation("
            ":owner,'strategy',:operation,true)",
            "SELECT gmi.model_queue_command(:owner,'strategy',:operation,'enter')",
        ):
            refused(c, text(statement), params, "not current")
        assert c.scalar(
            text(
                "SELECT gmi.require_product_job_operation("
                ":owner,'strategy',:operation,false)"
            ),
            params,
        )
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                refused(c, SOURCE, params, "execution lease")
                refused(c, BIND, params | dict(bind=False), "execution lease")
                stale.rollback()
        root = c.scalar(
            text(
                "SELECT operation_id FROM gmi.daily_product_operations "
                "WHERE owner_user_id=:owner AND attempt_id=:request AND kind='research'"
            ),
            p,
        )
        refused(c, SOURCE, params | dict(operation=root, family="joint"), "not current")
        # Fault-injected phase clock; no stored deadline or authorization is changed.
        with c.begin_nested() as expired:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            definition = source_phase.PHASE.replace(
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
            refused(c, SOURCE, params, "not current")
            refused(c, BIND, params | dict(bind=False), "not current")
            expired.rollback()
        assert c.scalar(SOURCE, params)
        for table, column in (
            ("model_queue", "operation_id"),
            ("model_executions", "operation_id"),
            ("strategy_attempts", "run_id"),
        ):
            assert (
                c.scalar(
                    text(f"SELECT count(*) FROM gmi.{table} WHERE {column}=:operation"),
                    params,
                )
                == 0
            )
        assert c.execute(LINK, p).one() == link
        point.rollback()
    assert c.execute(LINK, p).first() is None
    return [
        "competition phase binds the same owner/request/strategy identity; no models",
        "duplicate bind/identity, wrong hash, wrong family and unbound source rejected",
        "source binding grants no fresh model admission; settlement gate retained",
        "stale worker/fence, expired phase and old research phase refuse sources",
    ]
