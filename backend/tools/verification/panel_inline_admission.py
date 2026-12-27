"""Optional SC170 admission exercise on the isolated SC166 role mirror.

Only the historical roster and negative fixtures use table injection. The two
success paths execute the deployed gateways, including operator and session
guards. Counterexamples also inspect each installed hold gate in isolation.
"""

from functools import partial
from uuid import uuid5

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import (
    evaluation_admission,
    evaluation_gateway,
    evaluation_lane,
    evaluation_panel_execution,
    evaluation_panel_inline,
)
from tools.verification import combined_panel_probe as books
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_inline_mirror as inline
from tools.verification import panel_recovery_mirror as mirror
from tools.verification.offline_isolation import attest_offline_cli_guards

_CHECKS = (evaluation_admission.CONTROL, evaluation_lane.ENTER)
_ENTER = next(r.signature for r in evaluation_gateway._ROUTES if r.name == "enter")


def _snapshot(reader):
    with reader.begin():
        sql = reader.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert sql(
            "SELECT array_agg(singleton ORDER BY singleton) "
            "FROM panel_fixture.evaluation_panel_isolations"
        ).scalar_one() == [1, 2]
        state = sql(
            """SELECT relacl,relrowsecurity,relforcerowsecurity,
                (SELECT array_agg(pg_get_constraintdef(oid) ORDER BY conname)
                 FROM pg_constraint WHERE conrelid=r.oid),
                (SELECT jsonb_agg(to_jsonb(p) ORDER BY polname)
                 FROM pg_policy p WHERE p.polrelid=r.oid),
                pg_get_functiondef(
                    'panel_fixture.evaluation_panel_isolated(uuid,uuid,uuid)'
                    ::regprocedure),
                (SELECT jsonb_agg(to_jsonb(q))
                 FROM panel_fixture.product_queue_control q)
            FROM pg_class r
            WHERE oid='panel_fixture.evaluation_panel_isolations'::regclass"""
        ).one()
        return books._books(reader), tuple(state)


def rollback(admin, seal, decision, operation):
    """Abort after the third hold was isolated, including its DDL, then reread."""
    attest_offline_cli_guards()
    assert __debug__ and admin.url.host == "127.0.0.1"
    with admin.connect() as reader:
        before = _snapshot(reader)
        armed = False
        try:
            with admin.begin() as c:
                assert c.connection.driver_connection.info.backend_pid != (
                    reader.connection.driver_connection.info.backend_pid
                )
                event.listen(c, "before_cursor_execute", inline._redirect, retval=True)
                try:
                    inline._closure(c, seal, decision)
                finally:
                    event.remove(c, "before_cursor_execute", inline._redirect)
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                assert c.exec_driver_sql(
                    "SELECT operation,seal,decision_pin "
                    "FROM panel_fixture.evaluation_panel_isolations WHERE singleton=3"
                ).one() == (operation, seal, decision)
                armed = True
                c.exec_driver_sql(
                    "DO $$ BEGIN RAISE EXCEPTION 'Synthetic abort' "
                    "USING ERRCODE='P9170'; END $$"
                )
        except DBAPIError as error:
            if not armed or error.orig.sqlstate != "P9170":
                raise
        else:
            raise AssertionError("Missing synthetic rollback.")
        assert _snapshot(reader) == before


def _install(c):
    sql = c.exec_driver_sql
    sql("GRANT USAGE ON SCHEMA panel_fixture TO gmi_operator_runtime")
    sql(
        "GRANT INSERT ON panel_fixture.evaluation_decisions, "
        "panel_fixture.evaluation_tickets, panel_fixture.model_queue "
        "TO gmi_auth_function_owner"
    )
    for signature, role in (
        (_CHECKS[0], "gmi_auth_function_owner"),
        (_CHECKS[1], "gmi_auth_function_owner"),
        (evaluation_gateway.DECIDE, "gmi_operator_runtime"),
        (_ENTER, "gmi_authenticated_runtime"),
    ):
        ddl, owner = mirror._definition(sql, signature)
        if signature in _CHECKS:
            assert owner == "gmi_schema_owner"
            ddl = evaluation_panel_inline.holds(evaluation_panel_execution.holds(ddl))
        else:
            assert owner == "gmi_auth_function_owner"
        ddl = mirror._mirror(ddl).replace(
            "panel_fixture.password_policy_lock(", "gmi.password_policy_lock("
        )
        sql(ddl, execution_options={"no_parameters": True})
        name = "panel_fixture." + signature
        sql(f"ALTER FUNCTION {name} OWNER TO {owner}")
        sql(f"REVOKE ALL ON FUNCTION {name} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION {name} TO {role}")


def _predicate(ddl):
    start = ddl.index("EXISTS (SELECT FROM panel_fixture.evaluation_holds")
    end = "WHERE first_hold.singleton=1 AND first_hold.operation=panel_prior))"
    hold = ddl[start : ddl.index(end, start) + len(end)]
    assert hold.count("SELECT second_hold.operation") == 2
    return "SELECT " + hold + " FROM (VALUES (%s::uuid)) seed(panel_prior)"


def _counterexamples(c, scope, ticket):
    sql = c.exec_driver_sql
    expressions = tuple(
        _predicate(
            sql(
                "SELECT pg_get_functiondef(%s::regprocedure)",
                ("panel_fixture." + signature,),
            ).scalar_one()
        )
        for signature in _CHECKS
    )
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    pending, identity, first = sql(
        """SELECT panel_fixture.evaluation_panel_prior(%s,%s,NULL),
        panel_fixture.evaluation_panel_prior(%s,%s,%s),operation
        FROM panel_fixture.evaluation_panel_isolations WHERE singleton=1""",
        (scope.owner, scope.study, scope.owner, scope.study, ticket),
    ).one()
    assert pending == identity == first and first
    other = uuid5(ticket, "unrelated")
    for expression in expressions:
        assert sql(expression, (first,)).scalar_one() is False
        for missing in (None, other):
            assert sql(expression, (missing,)).scalar_one() is True
    sql("RESET ROLE")
    before = books._books(c)
    for case in (
        "UPDATE panel_fixture.evaluation_panel_r2 SET owner_id=%s WHERE singleton=8",
        "UPDATE panel_fixture.evaluation_panel_r2 SET old_task=%s WHERE singleton=6",
        "INSERT INTO panel_fixture.evaluation_holds(operation) VALUES (%s)",
    ):
        with c.begin_nested() as savepoint:
            assert sql(case, (other,)).rowcount == 1
            sql("SET LOCAL ROLE gmi_auth_function_owner")
            for expression in expressions:
                assert sql(expression, (first,)).scalar_one() is True
            savepoint.rollback()
        assert books._books(c) == before


def _wrong(call, *args):
    try:
        call(*args)
    except DBAPIError as error:
        if error.orig.sqlstate != "P0002":
            raise
    else:
        raise AssertionError("Wrong trial or ticket entered.")


def control(admin, runtime, scope, ticket, packet):
    attest_offline_cli_guards()
    operator = runtime.operator_engine
    assert __debug__ and admin.url.host == operator.url.host == "127.0.0.1"
    assert admin.url.database == operator.url.database
    with admin.begin() as c:
        _install(c)
        _counterexamples(c, scope, ticket)
    permission = uuid5(ticket, "allow")

    def decide(trial):
        with operator.begin() as c:
            return c.exec_driver_sql(
                "SELECT panel_fixture.study_decide("
                "%s,%s,%s,%s,%s,%s,'allow',0,%s,NULL)",
                (
                    permission,
                    scope.study,
                    scope.owner,
                    trial,
                    scope.seal,
                    packet.scope,
                    packet.order.closes,
                ),
            ).scalar_one()

    _wrong(decide, uuid5(ticket, "wrong trial"))
    assert decide(packet.trial) is True
    return permission


def enter(admin, engine, proof, gateway, scope, store, permission):
    attest_offline_cli_guards()
    assert __debug__ and engine.url.host == admin.url.host == "127.0.0.1"
    assert engine.url.database == admin.url.database
    ticket = store.ticket
    with admin.begin() as c:
        c.exec_driver_sql("SET TRANSACTION READ ONLY")
        before = books._books(c)
        started = ticket.opens
        assert c.exec_driver_sql(
            "SELECT %s BETWEEN decided AND clock_timestamp() "
            "FROM panel_fixture.evaluation_decisions "
            "WHERE study=%s AND request_id=%s AND lane=0",
            (started, scope.study, permission),
        ).scalar_one()
    cmd = partial(
        turn._command, engine, proof, gateway, scope, "enter", routes={"enter": _ENTER}
    )
    args = ticket.binding, permission, started
    _wrong(cmd, uuid5(ticket.ticket, "wrong task"), *args)
    finish = cmd(ticket.ticket, *args)
    assert started < finish <= ticket.deadline
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert sql(
            """SELECT t.ticket,t.binding,t.opens,t.deadline,q.session_id
               FROM panel_fixture.evaluation_tickets t
               JOIN panel_fixture.model_queue q ON q.operation_id=t.ticket
               JOIN panel_fixture.evaluation_risk_checks a USING(ticket)
               WHERE t.study=%s AND t.lane=0 AND t.stopped IS NULL
                 AND q.owner_user_id=%s AND q.kind='experiment' AND q.state='ready'
                 AND q.deadline=t.deadline AND a.reason='admit'""",
            (scope.study, scope.owner),
        ).one() == (ticket.ticket, ticket.binding, started, finish, proof.session)
        assert {
            i
            for i, (a, b) in enumerate(zip(before, books._books(c), strict=True))
            if a != b
        } == {5}
    store.ticket = ticket.model_copy(update=dict(opens=started, deadline=finish))
    store.now = started
    store.recover()
