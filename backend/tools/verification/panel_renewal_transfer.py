"""Disconnected SC172 PG fixture. Prove rollback and five same-risk transfers."""

import json
from collections import Counter
from dataclasses import asdict
from functools import partial
from types import SimpleNamespace
from uuid import uuid5

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    continuation_upgrade,
    evaluation_actions,
    evaluation_panel_gates,
    evaluation_panel_phase,
    evaluation_renewal_isolation,
    intake_upgrade,
    panel_blocks_upgrade,
    panel_renewal_capacity,
    panel_renewal_upgrade,
)
from game_market_intel.storage.postgresql import evaluation_panel_assessment as risk
from game_market_intel.storage.postgresql import evaluation_panel_intent as intent
from game_market_intel.storage.postgresql import evaluation_panel_relay as relay
from game_market_intel.storage.postgresql import evaluation_panel_renewal as changes
from game_market_intel.storage.postgresql import evaluation_renewal_preview as permit
from tools.verification import choice_panel_probe as prior
from tools.verification import combined_panel_probe as books
from tools.verification import panel_assessment_probe
from tools.verification import panel_inline_admission as gates
from tools.verification import panel_inline_mirror as inline
from tools.verification import panel_recovery_mirror as mirror
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards


def _redirect(conn, cursor, statement, params, context, many):
    sql = _local(statement)
    for key in ("renewal_seal", "renewal_decision"):
        sql = sql.replace("'panel_fixture." + key + "'", "'gmi." + key + "'")
    return sql, params


def _closure(c, seal, decision, operation):
    sql = c.exec_driver_sql
    event.listen(c, "before_cursor_execute", _redirect, retval=True)
    try:
        sql("SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'")
        intake_upgrade.lock_controls(c)
        before = books._books(c)
        # Only the synthetic administrator can restore the scratch CTAS keys.
        sql("RESET ROLE")
        sql("CREATE TABLE panel_fixture.users(user_id uuid PRIMARY KEY)")
        sql(
            "INSERT INTO panel_fixture.users SELECT DISTINCT owner_id "
            "FROM panel_fixture.evaluation_panel_isolations"
        )
        sql(
            "GRANT REFERENCES ON panel_fixture.users, "
            "panel_fixture.evaluation_panel_isolations TO gmi_schema_owner"
        )
        sql("ALTER TABLE panel_fixture.evaluation_holds ADD UNIQUE(operation)")
        sql("ALTER TABLE panel_fixture.evaluation_contacts ADD UNIQUE(contact)")
        # The synthetic deployment has the same restricted DDL role.
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql(evaluation_renewal_isolation.STORAGE, execution_options=mirror._RAW)
        sql(risk.STORAGE, execution_options=mirror._RAW)
        sql("SET LOCAL ROLE gmi_auth_function_owner")

        def refuse(pin, state):
            sql("SAVEPOINT negative")
            try:
                panel_renewal_upgrade._closed(c, pin, decision)
            except DBAPIError as exc:
                if exc.orig.sqlstate != state:
                    raise
                sql("ROLLBACK TO SAVEPOINT negative")
                sql("RELEASE SAVEPOINT negative")
            else:
                raise AssertionError("Accepted a foreign or repeated isolation.")

        refuse(_digest("wrong-renewal-origin"), "P0002")
        assert books._books(c) == before
        panel_renewal_upgrade._closed(c, seal, decision)
        assert sql(
            "SELECT operation,seal,decision_pin FROM panel_fixture."
            "evaluation_panel_isolations WHERE singleton=5"
        ).one() == (operation, seal, decision)
        after = books._books(c)
        assert {
            i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b
        } == {6, 9, 10}
        refuse(seal, "P0001")
        assert books._books(c) == after
        sql("RESET ROLE")
        return after
    finally:
        event.remove(c, "before_cursor_execute", _redirect)


def _snapshot(reader):
    with reader.begin():
        sql = reader.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        state = sql(
            """SELECT relacl,relrowsecurity,relforcerowsecurity,
              (SELECT array_agg(pg_get_constraintdef(oid) ORDER BY conname)
               FROM pg_constraint WHERE conrelid=r.oid),
              (SELECT jsonb_agg(to_jsonb(p) ORDER BY polname)
               FROM pg_policy p WHERE p.polrelid=r.oid),
              pg_get_functiondef(
                'panel_fixture.evaluation_panel_isolated(uuid,uuid,uuid)'
                ::regprocedure),
              (SELECT array_agg(singleton ORDER BY singleton)
               FROM panel_fixture.evaluation_panel_isolations)
            FROM pg_class r
            WHERE oid='panel_fixture.evaluation_panel_isolations'::regclass"""
        ).one()
        assert state[-1] == [1, 2, 3, 4]
        return books._books(reader), tuple(state)


def _rollback(admin, reader, *args):
    before = _snapshot(reader)
    armed = False
    try:
        with admin.begin() as c:
            assert c.connection.driver_connection.info.backend_pid != (
                reader.connection.driver_connection.info.backend_pid
            )
            _closure(c, *args)
            armed = True
            c.exec_driver_sql(
                "DO $$ BEGIN RAISE EXCEPTION 'Synthetic abort' "
                "USING ERRCODE='P9172'; END $$"
            )
    except DBAPIError as exc:
        if not armed or exc.orig.sqlstate != "P9172":
            raise
    else:
        raise AssertionError("Missing synthetic isolation rollback.")
    assert _snapshot(reader) == before


def _gateways(c, login):
    # The SC171 admission probe already installed both real control routes.
    # Upgrade their checks in place, preserving their privileges.
    sql = c.exec_driver_sql
    prior._apply(
        c,
        login,
        inline._definition(c, evaluation_panel_gates.PRIOR),
        SimpleNamespace(
            STORAGE=changes.STORAGE,
            DEFINITION=changes.DEFINITION,
            SIGNATURE="evaluation_blocks_unknown(uuid,uuid,uuid)",
            references=changes.references,
            link=changes.link,
            read=changes.read,
            custody=changes.custody,
            prior=changes.prior,
        ),
        permit,
    )
    sql(_local(relay.STORAGE), execution_options=mirror._RAW)
    sql("ALTER TABLE panel_fixture.evaluation_panel_relay OWNER TO gmi_schema_owner")
    sql("ALTER TABLE panel_fixture.evaluation_panel_preview OWNER TO gmi_schema_owner")
    sql("GRANT USAGE ON SCHEMA panel_fixture TO gmi_operator_runtime")
    for signature, rewrite in (
        ("model_risk_availability(uuid,bigint)", panel_renewal_capacity._availability),
        (evaluation_actions.RESERVE, changes.reserve),
        (
            continuation_upgrade._MONEY,
            lambda sql: panel_renewal_capacity.confirm(changes.holds(sql)),
        ),
        *((sig, changes.holds) for sig in gates._CHECKS),
        (intent.CLAIM, changes.guard),
        (intent.RENEW, changes.guard),
        (intent.ACCEPT, changes.accept),
    ):
        ddl = mirror._mirror(rewrite(inline._definition(c, signature)))
        ddl = ddl.replace(
            "panel_fixture.password_policy_lock(", "gmi.password_policy_lock("
        )
        sql(ddl, execution_options=mirror._RAW)
    sql("GRANT CREATE ON SCHEMA panel_fixture TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in (changes.startup(), permit.phase(), relay.SEND, relay.CONSUME):
        sql(mirror._mirror(ddl), execution_options=mirror._RAW)
    sql("RESET ROLE")
    sql("REVOKE CREATE ON SCHEMA panel_fixture FROM gmi_auth_function_owner")
    for signature in (
        intent.WAKE,
        evaluation_panel_phase.READ,
        relay.ROUTE.signature,
        *(r.signature for r in intent.ROUTES),
    ):
        acl = sql(
            "SELECT has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE'),"
            "pg_get_userbyid(proowner) FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "panel_fixture." + signature),
        ).one()
        assert tuple(acl) == (True, False, "gmi_auth_function_owner")


def _upgrade(
    admin, login, seal, decision, operation, grant, witness, *, production_days=False
):
    attest_offline_cli_guards()
    grant = panel_renewal_upgrade.Preview(
        **asdict(grant), fingerprint=witness.fingerprint, reader=witness.reader
    )
    grant.validate(seal, decision)
    params = dict(**asdict(grant), old_seal=seal, decision=decision)
    admitted = text("SELECT " + _local(permit.ADMITTED))
    with admin.connect() as reader:
        _rollback(admin, reader, seal, decision, operation)
        with admin.begin() as c:
            expected = _closure(c, seal, decision, operation)
            _exposure_boundary(c, grant.owner)
            _gateways(c, login)
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            for insertion in (permit.INSERT, relay.INSERT):
                assert c.execute(text(_local(insertion)), params).rowcount == 1
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.execute(admitted, params).scalar_one() is True
            assert books._books(c) == expected
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql(
                _local(evaluation_renewal_isolation.POST_ASSESSMENT_SQL),
                execution_options=mirror._RAW,
            )
        with reader.begin():
            sql = reader.exec_driver_sql
            sql("SET TRANSACTION READ ONLY")
            sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert books._books(reader) == expected
            # Exposure conversion is a separate maintenance transaction.
            rows = sql(
                """SELECT singleton,operation,seal,decision_pin,account_day,
                    panel_fixture.evaluation_balances(owner_id,account_day) AS live,
                    before_balances,after_balances,
                    panel_fixture.evaluation_panel_isolated(owner_id,study,ticket),
                    has_table_privilege(current_user,
                        'panel_fixture.evaluation_panel_isolations','INSERT')
                FROM panel_fixture.evaluation_panel_isolations ORDER BY singleton"""
            ).all()
            assert [r.singleton for r in rows] == [1, 2, 3, 4, 5]
            assert rows[-1][:4] == (5, operation, seal, decision)
            assert [r[8] for r in rows] == [False] * 5
            days = Counter(r.account_day for r in rows)
            for row in rows:
                a, b, day = row.live
                assert a == b and a[0] == 5 * UNIT and a[3] == 0 and not row[9]
                assert day[0] == UNIT * days[row.account_day]
                before, after = row[6:8]
                assert after == [before[0][:3] + [0], before[1][:3] + [0], before[2]]
            assert rows[-1].live == rows[-1].after_balances
            old = tuple(
                panel_blocks_upgrade.Preview(*row)
                for row in sql(
                    "SELECT owner_id,study,seal,release,ticket,history_pin,"
                    "projection_pin,ledger_pin,cutoff "
                    "FROM panel_fixture.evaluation_panel_preview "
                    "WHERE singleton BETWEEN 1 AND 6 ORDER BY singleton"
                )
            )
            assert len(old) == 6
        _convert(
            admin,
            reader,
            grant.owner,
            expected,
            days,
            params,
            admitted,
            production_days,
        )
    with admin.begin() as c:
        c.exec_driver_sql(
            "UPDATE panel_fixture.product_queue_control "
            "SET accepting=true,claiming=true"
        )
        c.exec_driver_sql("UPDATE panel_fixture.research_cost_control SET enabled=true")
    return old


def _transfer(c, owner, approved):
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='1s'; SET LOCAL statement_timeout='5s'")
    event.listen(c, "before_cursor_execute", _redirect, retval=True)
    try:
        intake_upgrade.lock_controls(c)
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        panel_renewal_upgrade.require_closed(c)
        sql("RESET ROLE")
    finally:
        event.remove(c, "before_cursor_execute", _redirect)
    sql(
        "SELECT set_config('app.current_user_id',%s,true),"
        "set_config('gmi.transfer_rows',%s,true),"
        "set_config('gmi.transfer_decision',%s,true)",
        (str(owner), json.dumps(approved), _digest("assess-five")),
    )
    statement = _local(risk._TRANSFER).replace(
        "'panel_fixture.transfer_", "'gmi.transfer_"
    )
    sql(statement, execution_options=mirror._RAW)


def _observe(reader, owner):
    with reader.begin():
        sql = reader.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        approved = sql(
            """SELECT jsonb_agg(jsonb_build_array(operation,account_day,
               contact,seal,decision_pin) ORDER BY singleton)
               FROM panel_fixture.evaluation_panel_isolations WHERE owner_id=%s""",
            (owner,),
        ).scalar_one()
        audit = sql(
            """SELECT operation,units,before_balances,after_balances
               FROM panel_fixture.evaluation_panel_assessments ORDER BY singleton"""
        ).all()
        assert not sql(
            "SELECT has_table_privilege(current_user,"
            "'panel_fixture.evaluation_panel_assessments','INSERT')"
        ).scalar_one()
        return books._books(reader), approved, audit


def _exposure_boundary(c, owner):
    """Match the shared ordinary and experiment ceiling at one-unit resolution."""
    sql = c.exec_driver_sql
    remaining = (
        sql(
            "SELECT max_held_units FROM panel_fixture.model_risk_control "
            "WHERE singleton=1"
        ).scalar_one()
        - 5 * UNIT
    )
    assert remaining > UNIT
    for requested, expected in (
        (0, "available"),
        (UNIT, "available"),
        (remaining, "available"),
        (remaining + 1, "risk_budget"),
    ):
        actual = sql(
            "SELECT panel_fixture.model_risk_availability(%s,%s)",
            (owner, requested),
        ).scalar_one()
        assert actual == expected


def _post_transfer_conflict(admin, reader, actor, run, owner, approved, other, valid):
    """Inject a single unit only after all five audit inserts in the mirror."""
    attest_offline_cli_guards()
    assert actor.url.host == admin.url.host == "127.0.0.1"
    with admin.begin() as c:
        c.exec_driver_sql(
            """CREATE FUNCTION panel_fixture.inject_last_gap() RETURNS trigger
               LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
               BEGIN
                 IF NEW.singleton=5 THEN
                   IF (SELECT count(*) FROM panel_fixture.evaluation_panel_assessments)
                       <> 5 THEN RAISE EXCEPTION 'Not the last insert'; END IF;
                   UPDATE panel_fixture.research_cost_owners SET assessed_units=1
                    WHERE owner_user_id=current_setting('fixture.other_owner')::uuid
                      AND owner_user_id<>NEW.owner_id AND assessed_units=0;
                   IF NOT FOUND THEN RAISE EXCEPTION 'No conflict injected'; END IF;
                 END IF;
                 RETURN NEW;
               END $$"""
        )
        c.exec_driver_sql(
            """CREATE TRIGGER last_gap AFTER INSERT ON
               panel_fixture.evaluation_panel_assessments FOR EACH ROW
               EXECUTE FUNCTION panel_fixture.inject_last_gap()"""
        )
    try:
        with actor.begin() as c:
            c.exec_driver_sql(
                "SELECT set_config('fixture.other_owner',%s,true)", (str(other),)
            )
            run(c, owner, approved)
    except DBAPIError as exc:
        if exc.orig.sqlstate != "B1724":
            raise
    else:
        raise AssertionError("Missing post-transfer rejection.")
    assert _observe(reader, owner) == valid
    with admin.begin() as c:
        c.exec_driver_sql(
            "DROP TRIGGER last_gap ON panel_fixture.evaluation_panel_assessments"
        )
        c.exec_driver_sql("DROP FUNCTION panel_fixture.inject_last_gap()")


def _convert(admin, reader, owner, expected, days, params, admitted, two_days):
    # Use the independent reader on both sides of every injected failure.
    baseline = _observe(reader, owner)
    assert len(baseline[0]) == 12
    before, approved, audit = baseline
    assert before == expected and len(approved) == 5 and not audit
    assert sorted(days.values()) == ([2, 3] if two_days else [1, 4])
    actor, run = admin, _transfer
    if two_days:
        actor, entry = panel_assessment_probe.prepared(admin)
        run = partial(panel_assessment_probe.invoke, entry=entry)
        other = uuid5(owner, "different-assessment")
        with admin.begin() as c:
            c.exec_driver_sql("INSERT INTO panel_fixture.users VALUES (%s)", (other,))
            assert (
                c.exec_driver_sql(
                    """INSERT INTO panel_fixture.research_cost_owners
                   (owner_user_id,eligible,limit_units,active_count,
                    held_units,spent_units,assessed_units,max_active)
                   VALUES (%s,false,1,0,0,0,0,1) RETURNING assessed_units""",
                    (other,),
                ).scalar_one()
                == 0
            )
    valid = _observe(reader, owner)
    with actor.connect() as c:
        with c.begin() as txn:
            run(c, owner, approved)
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert (
                c.exec_driver_sql(
                    "SELECT count(*) FROM panel_fixture.evaluation_panel_assessments"
                ).scalar_one()
                == 5
            )
            txn.rollback()
    assert _observe(reader, owner) == valid
    if two_days:
        # Keep every held amount unchanged. A single nano-unit spent on the
        # earlier UTC day must still block the actual transfer.
        try:
            with actor.begin() as c:
                sql = c.exec_driver_sql
                sql("SET LOCAL ROLE gmi_auth_function_owner")
                field = sql(
                    """UPDATE panel_fixture.daily_product_days
                       SET usage=usage || jsonb_build_object('spent_units',
                           coalesce((usage->>'spent_units')::bigint,0)+1)
                       WHERE owner_user_id=%s AND day=%s
                       RETURNING (usage->>'spent_units')::bigint""",
                    (owner, min(days)),
                ).scalar_one()
                assert field > 0
                sql("RESET ROLE")
                run(c, owner, approved)
        except DBAPIError as exc:
            if exc.orig.sqlstate != "B1721":
                raise
        else:
            raise AssertionError("Accepted a different earlier daily balance.")
        assert _observe(reader, owner) == valid
        # The same extra owner with a one-unit discrepancy must now fail.
        with admin.begin() as c:
            assert (
                c.exec_driver_sql(
                    "UPDATE panel_fixture.research_cost_owners SET assessed_units=1 "
                    "WHERE owner_user_id=%s AND assessed_units=0 "
                    "RETURNING assessed_units",
                    (other,),
                ).scalar_one()
                == 1
            )
        altered = _observe(reader, owner)
        assert altered != valid
        try:
            with actor.begin() as c:
                run(c, owner, approved)
        except DBAPIError as exc:
            if exc.orig.sqlstate != "B1723":
                raise
        else:
            raise AssertionError("Accepted a different site assessment.")
        assert _observe(reader, owner) == altered
        with admin.begin() as c:
            assert (
                c.exec_driver_sql(
                    "UPDATE panel_fixture.research_cost_owners SET assessed_units=0 "
                    "WHERE owner_user_id=%s AND assessed_units=1 "
                    "RETURNING assessed_units",
                    (other,),
                ).scalar_one()
                == 0
            )
        assert _observe(reader, owner) == valid
        _post_transfer_conflict(
            admin, reader, actor, run, owner, approved, other, valid
        )
        with admin.begin() as c:
            assert (
                c.exec_driver_sql(
                    "DELETE FROM panel_fixture.research_cost_owners "
                    "WHERE owner_user_id=%s RETURNING assessed_units",
                    (other,),
                ).scalar_one()
                == 0
            )
            assert (
                c.exec_driver_sql(
                    "DELETE FROM panel_fixture.users WHERE user_id=%s "
                    "RETURNING user_id",
                    (other,),
                ).scalar_one()
                == other
            )
        assert _observe(reader, owner) == baseline
    # Reverse just two same-day operations so Python still accepts dates.
    swapped = list(approved)
    swapped[-3], swapped[-2] = approved[-2], approved[-3]
    try:
        with actor.begin() as c:
            run(c, owner, swapped)
    except DBAPIError as exc:
        if exc.orig.sqlstate != "B1722":
            raise
    else:
        raise AssertionError("Accepted reordered operations.")
    assert _observe(reader, owner) == baseline
    with actor.begin() as c:
        run(c, owner, approved)
    after = _observe(reader, owner)
    with admin.begin() as c:
        _exposure_boundary(c, owner)
    books_after, same, audit = after
    assert same == approved and len(audit) == 5
    assert {
        i for i, (a, b) in enumerate(zip(before, books_after, strict=True)) if a != b
    } == {9, 10, 11}
    for row, original in zip(audit, approved, strict=True):
        assert str(row.operation) == original[0] and row.units == UNIT
        for old, new in zip(row.before_balances, row.after_balances, strict=True):
            assert new == [old[0] - UNIT, old[1], old[2] + UNIT, *old[3:]]
    with reader.begin():
        reader.exec_driver_sql("SET TRANSACTION READ ONLY")
        reader.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert reader.execute(admitted, params).scalar_one() is True
    with actor.begin() as c:
        try:
            run(c, owner, approved)
        except panel_renewal_upgrade.HeldProofRejected:
            # The locked production proof rejected replay. Do not rebuild SQL.
            pass
        else:
            raise AssertionError("Accepted previously assessed operations.")
    assert _observe(reader, owner) == after
