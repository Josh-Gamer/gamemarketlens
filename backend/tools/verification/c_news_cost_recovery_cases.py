"""Fault-injected C fee recovery; never infer zero after a recorded dispatch."""

from sqlalchemy import text

from tools.verification.c_news_model_cost_cases import CLOSE, COST, ROW, TICKET
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied

REAP = text("SELECT gmi.reap_model_queue()")
EXPIRE = text(
    "UPDATE gmi.model_queue SET created_at=clock_timestamp()-interval '2 seconds',"
    "deadline=clock_timestamp()-interval '1 second' "
    "WHERE kind='news' AND operation_id=:operation"
)
RECOVERED = text(
    "SELECT released_undispatched,retained_unknown FROM gmi.model_queue_recoveries "
    "WHERE kind='news' AND operation_id=:operation"
)
UNKNOWN = text(
    "INSERT INTO gmi.model_executions(kind,operation_id,stage,owner_user_id,binding) "
    "VALUES('research',:operation,'extraction',:owner,'{}'::jsonb)"
)


def verify(c, p, baseline, owner):
    held = c.execute(ROW, p).one()
    ticket = c.execute(TICKET, p).one()
    costs = c.execute(COST, p).one()
    accounting = c.execute(ACCOUNTING, p).one()
    # A late accounting failure must undo closure AND queue finishing.
    with c.begin_nested() as broken:
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET held_units=0 "
                "WHERE owner_user_id=:owner"
            ),
            p,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, CLOSE, p, "owner closure unavailable")
        assert c.execute(ROW, p).one() == held
        assert c.execute(TICKET, p).one() == ticket
        assert c.execute(ACCOUNTING, p).one() == accounting
        broken.rollback()
    # This is deliberate inconsistent isolated data, not a supported C dispatch:
    # its presence must block any zero-usage inference even under another kind.
    with c.begin_nested() as unknown:
        c.exec_driver_sql("RESET ROLE")
        c.execute(UNKNOWN, p)
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, CLOSE, p, "cannot infer undispatched usage")
        assert c.execute(ROW, p).one() == held
        assert c.execute(TICKET, p).one() == ticket
        assert c.execute(COST, p).one() == costs
        c.exec_driver_sql("RESET ROLE")
        c.execute(EXPIRE, p)
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, REAP, p, "cannot infer undispatched usage")
        assert c.execute(ROW, p).one() == held
        assert c.execute(TICKET, p).one()[0] == "running"
        assert c.execute(RECOVERED, p).first() is None
        assert c.execute(ACCOUNTING, p).one() == accounting
        unknown.rollback()
    with c.begin_nested() as expired:
        c.exec_driver_sql("RESET ROLE")
        c.execute(EXPIRE, p)
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        # The fixture administrator is an operator; remove that exception when
        # checking the ordinary internal owner, without granting any privilege.
        with c.begin_nested() as identity:
            c.exec_driver_sql("SET LOCAL SESSION AUTHORIZATION gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert (
                c.scalar(
                    text(
                        "SELECT pg_has_role(session_user,"
                        "'gmi_operator_runtime','member')"
                    )
                )
                is False
            )
            # Injected permit expiry, not natural waiting or restart evidence.
            denied(c, CLOSE, p, "execution expired")
            identity.rollback()
        assert c.scalar(REAP) >= 1
        assert c.execute(TICKET, p).one()[0] == "expired"
        assert c.execute(ROW, p).one()[3:7] == ("released", "released", True, True)
        assert c.execute(RECOVERED, p).one() == (held[1] + held[2], 0)
        assert c.execute(COST, p).one() == owner
        assert c.execute(ACCOUNTING, p).one() == baseline
        assert c.scalar(REAP) == 0
        assert c.scalar(CLOSE, p) is False
        assert (
            c.scalar(
                text("SELECT gmi.daily_product_operations_fenced(:owner,:request)"), p
            )
            is True
        )
        expired.rollback()
    assert c.execute(ROW, p).one() == held
    assert c.execute(TICKET, p).one() == ticket
    assert c.execute(COST, p).one() == costs
    assert c.execute(ACCOUNTING, p).one() == accounting
    return [
        "late C counter failure rolls back queue, fees and shared counters",
        "recorded dispatch blocks zero-usage close and expiry refund atomically",
        "injected C expiry refunds only unused reserve; repeat reap changes nothing",
    ]
