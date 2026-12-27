"""SC170 role and receipt checks on the disposable synthetic SC166 mirror.

This exercises real isolation under the migration roles. CTAS function
installation is only a mirror, never a catalog or deployment attestation.
"""

from dataclasses import asdict, replace
from time import sleep
from types import SimpleNamespace
from uuid import uuid5

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
    UNIT,
)
from game_market_intel.storage.postgresql import (
    continuation_upgrade,
    evaluation_actions,
    evaluation_inline_isolation,
    evaluation_inline_shape,
    evaluation_panel_gates,
    evaluation_panel_phase,
    intake_upgrade,
    panel_inline_upgrade,
)
from game_market_intel.storage.postgresql import evaluation_inline_preview as permit
from game_market_intel.storage.postgresql import evaluation_panel_inline as changes
from game_market_intel.storage.postgresql import evaluation_panel_intent as intent
from game_market_intel.storage.postgresql.evaluation_store import Scope
from tools.verification import choice_panel_probe as prior
from tools.verification import combined_panel_probe as books
from tools.verification import panel_recovery_mirror as mirror
from tools.verification.citation_panel_fixture import _projection
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards

_RAW = {"no_parameters": True}


def retire(admin, scope, ticket, operation):
    """Close the confirmed execution and wait outside every transaction."""
    attest_offline_cli_guards()
    assert __debug__ and admin.url.host == "127.0.0.1"
    with admin.begin() as c:
        sql = c.exec_driver_sql
        stop = sql("SELECT clock_timestamp()").scalar_one()
        for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
            assert (
                sql(
                    f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s "
                    f"WHERE study=%s AND {field} IS NULL",
                    (stop, scope.study),
                ).rowcount
                == 1
            )
        assert (
            sql(
                "UPDATE panel_fixture.evaluation_tickets SET stopped=%s "
                "WHERE ticket=%s AND stopped IS NULL",
                (stop, ticket),
            ).rowcount
            == 1
        )
        assert (
            sql(
                "UPDATE panel_fixture.model_queue SET finished_at=%s,state='cancelled' "
                "WHERE operation_id=%s AND state='ready'",
                (stop, ticket),
            ).rowcount
            == 1
        )
        sql(
            "INSERT INTO panel_fixture.evaluation_decisions(study,lane,decided) "
            "VALUES(%s,-2,%s)",
            (scope.study, stop),
        )
        sql(
            "UPDATE panel_fixture.product_queue_control "
            "SET accepting=false,claiming=false"
        )
        sql("UPDATE panel_fixture.research_cost_control SET enabled=false")
        seconds = sql(
            """SELECT extract(epoch FROM greatest(l.until_at,
                 least(t.deadline,h.dispatched+interval '240 seconds'))
                 -clock_timestamp())
               FROM panel_fixture.evaluation_tickets t
               JOIN panel_fixture.evaluation_leases l USING(ticket)
               JOIN panel_fixture.evaluation_positions v USING(ticket)
               JOIN panel_fixture.evaluation_holds h USING(operation)
               WHERE t.ticket=%s AND v.position=4 AND v.operation=%s""",
            (ticket, operation),
        ).scalar_one()
    assert seconds <= 240
    print("synthetic-inline", "wait_sc169_confirmation", flush=True)
    sleep(max(0, float(seconds)) + 0.05)


def _redirect(conn, cursor, statement, params, context, many):
    sql = _local(statement)
    for key in ("inline_seal", "inline_decision"):
        sql = sql.replace("'panel_fixture." + key + "'", "'gmi." + key + "'")
    return sql, params


def _refusal(c, seal, decision, expected):
    # ROLLBACK TO leaves a live subtransaction. Release it before the real
    # isolation, whose inserted row must have the top-level transaction's xid.
    c.exec_driver_sql("SAVEPOINT inline_negative")
    try:
        panel_inline_upgrade._closed(c, seal, decision)
    except DBAPIError as error:
        if error.orig.sqlstate != expected:
            raise
        c.exec_driver_sql("ROLLBACK TO SAVEPOINT inline_negative")
        c.exec_driver_sql("RELEASE SAVEPOINT inline_negative")
    else:
        raise AssertionError("Unexpected admission of a substituted or replayed pin.")


def _closure(c, seal, decision):
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'")
    intake_upgrade.lock_controls(c)
    before = books._books(c)
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(evaluation_inline_isolation.STORAGE, execution_options=_RAW)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    _refusal(c, _digest("wrong inline predecessor"), decision, "P0002")
    assert books._books(c) == before
    panel_inline_upgrade._closed(c, seal, decision)
    after = books._books(c)
    assert {
        i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b
    } == {6, 9, 10}
    _refusal(c, seal, decision, "P0001")
    assert books._books(c) == after
    sql("RESET ROLE")
    return after


def _definition(c, signature):
    ddl = c.exec_driver_sql(
        "SELECT pg_get_functiondef(oid) FROM pg_proc WHERE oid=%s::regprocedure",
        ("panel_fixture." + signature,),
    ).scalar_one()
    return ddl.replace("panel_fixture.", "gmi.")


def _gateways(c, login):
    sql = c.exec_driver_sql
    # Reuse the real preview and authenticated reader installation checks.
    prior._apply(
        c,
        login,
        _definition(c, evaluation_panel_gates.PRIOR),
        SimpleNamespace(
            STORAGE=changes.STORAGE,
            DEFINITION=changes.DEFINITION,
            SIGNATURE="evaluation_launch_unknown(uuid,uuid,uuid)",
            references=changes.references,
            link=changes.link,
            read=changes.read,
            custody=changes.custody,
            prior=changes.prior,
        ),
        permit,
    )
    sql(mirror._mirror(evaluation_inline_shape.SHAPE), execution_options=_RAW)
    for signature, transform in (
        (evaluation_actions.RESERVE, changes.reserve),
        (continuation_upgrade._MONEY, changes.holds),
        (intent.CLAIM, changes.guard),
        (intent.RENEW, changes.guard),
        (intent.ACCEPT, changes.accept),
    ):
        ddl = transform(_definition(c, signature))
        sql(mirror._mirror(ddl), execution_options=_RAW)
    sql("GRANT CREATE ON SCHEMA panel_fixture TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(mirror._mirror(changes.startup()), execution_options=_RAW)
    sql(mirror._mirror(evaluation_panel_phase.DEFINITION), execution_options=_RAW)
    sql("RESET ROLE")
    sql("REVOKE CREATE ON SCHEMA panel_fixture FROM gmi_auth_function_owner")
    for signature in (
        intent.WAKE,
        evaluation_panel_phase.READ,
        *(r.signature for r in intent.ROUTES),
    ):
        acl = sql(
            "SELECT has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE'),"
            "pg_get_userbyid(proowner) FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "panel_fixture." + signature),
        ).one()
        assert tuple(acl) == (True, False, "gmi_auth_function_owner")


def upgrade(admin, login, seal, decision, operation, preview):
    attest_offline_cli_guards()
    assert __debug__ and admin.url.host == "127.0.0.1"
    preview.validate(seal, decision)
    params = dict(**asdict(preview), old_seal=seal, decision=decision)
    with admin.begin() as c:
        event.listen(c, "before_cursor_execute", _redirect, retval=True)
        try:
            expected = _closure(c, seal, decision)
        finally:
            event.remove(c, "before_cursor_execute", _redirect)
        _gateways(c, login)
        sql = c.exec_driver_sql
        assert c.execute(text(_local(permit.INSERT)), params).rowcount == 1
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.execute(text("SELECT " + _local(permit.ADMITTED)), params).scalar_one()
        assert books._books(c) == expected
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert books._books(c) == expected
        rows = sql(
            """SELECT singleton,operation,seal,decision_pin,
                panel_fixture.evaluation_balances(owner_id,account_day),
                before_balances,after_balances,
                panel_fixture.evaluation_panel_isolated(owner_id,study,ticket),
                has_table_privilege(current_user,
                    'panel_fixture.evaluation_panel_isolations','INSERT')
            FROM panel_fixture.evaluation_panel_isolations ORDER BY singleton"""
        ).all()
        first, second, third = rows
        assert first[0] == 1 and second[0] == 2
        assert third[:4] == (3, operation, seal, decision)
        assert [r[7] for r in rows] == [True, False, False]
        for row in rows:
            a, b, _ = row[4]
            assert a == b and a[0] == 3 * UNIT and a[3] == 0 and not row[8]
            before, after = row[5:7]
            assert after == [before[0][:3] + [0], before[1][:3] + [0], before[2]]
        assert third[4] == third[6]
        assert c.execute(text("SELECT " + _local(permit.ADMITTED)), params).scalar_one()
        old = tuple(
            panel_inline_upgrade.Preview(*row)
            for row in sql(
                "SELECT owner_id,study,seal,release,ticket,history_pin,projection_pin,"
                "ledger_pin,cutoff FROM panel_fixture.evaluation_panel_preview "
                "WHERE singleton IN (1,2,3,4) ORDER BY singleton"
            )
        )
        assert len(old) == 4
    with admin.begin() as c:
        c.exec_driver_sql(
            "UPDATE panel_fixture.product_queue_control "
            "SET accepting=true,claiming=true"
        )
        c.exec_driver_sql("UPDATE panel_fixture.research_cost_control SET enabled=true")
    return old


def enroll(c, original, grant, old, *, admission=False):
    attest_offline_cli_guards()
    assert original.synthetic and len(old) == 4
    slot = 9
    prefix = "inline"
    sql = c.exec_driver_sql
    study = uuid5(grant.study, "enrolled")
    task = uuid5(study, "choice-ticket")
    opened = sql("SELECT clock_timestamp()").scalar_one()
    plan = _projection(original, study, opened, CHOICE)
    reg = plan.registration.model_copy(update={"deployment": grant.release})
    plan = replace(plan, registration=reg)
    order = reg.order
    first, second = markers(reg)
    target = dict(
        study=study, owner_id=grant.owner, trial_id=reg.trial, deadline=order.closes
    )
    mandate = dict(**target, scope=reg.scope, seal=reg.seal)
    budget = reg.budget.model_dump(mode="json")
    books._insert(
        c,
        {
            "evaluation_mandates": [dict(**mandate, budget=budget)],
            "evaluation_plans": [mandate],
            "evaluation_packets": [dict(study=study, packet=reg.pack())],
            "evaluation_rosters": [
                dict(
                    **target,
                    opens=opened,
                    samples=reg.budget.samples,
                    approval=order.approval,
                    budget=budget,
                    research=budget["research"] if admission else None,
                    review=R2_LIMIT,
                )
            ],
            "evaluation_decisions": [
                dict(study=study, lane=i, decided=opened)
                for i in ((-1,) if admission else (-1, 0))
            ],
            "evaluation_tickets": [
                dict(study=study, **m.model_dump()) for m in (first, second)
            ],
            "evaluation_source_windows": [
                dict(
                    **target,
                    sample=t.sample,
                    target=t.target,
                    approval=order.approval,
                    opens=opened,
                    stopped_at=opened,
                )
                for t in order.selections
            ],
        },
    )
    params = dict(
        study=study,
        task=task,
        seal=reg.seal,
        release=reg.deployment,
        approval=order.approval,
        history=_digest(f"{prefix}-history"),
        projection=plan.pin,
        deadline=order.closes,
        ledger=grant.ledger,
    )
    link = text(
        "SELECT panel_fixture.evaluation_panel_link("
        "owner_id,:study,:task,old_study,old_task,:seal,:release,:approval,"
        ":history,:projection,:deadline,:ledger,research_paid) "
        "FROM panel_fixture.evaluation_panel_r2 "
        f"WHERE singleton={slot - 1}"
    )
    count = (
        f"SELECT count(*) FROM panel_fixture.evaluation_panel_r2 WHERE singleton={slot}"
    )
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for blocked in (*old, grant):
        for key in ("study", "task", "seal", "history", "projection"):
            c.execute(link, params | {key: getattr(blocked, key)}).one()
            assert sql(count).scalar_one() == 0
    c.execute(link, params).one()
    assert sql(count).scalar_one() == 1
    try:
        with c.begin_nested():
            c.execute(link, params).one()
    except DBAPIError as exc:
        if exc.orig.sqlstate != "23505":
            raise
    else:
        raise AssertionError("Duplicate enrollment.")
    assert sql(count).scalar_one() == 1
    sql("RESET ROLE")
    sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first.ticket, second.ticket, opened),
    )
    scope = Scope(grant.owner, study, reg.seal, reg.deployment)
    return scope, task, params["history"], plan
