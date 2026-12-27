"""Role mirror for a first-generation SC168 claim without acceptance.

Only invoked inside the disposable SC166 PG18 probe. Keep the real login,
queue authorization and account lock. Redirect all experiment state into the
synthetic schema. This does not verify the installed catalog fingerprint.
"""

from dataclasses import asdict
from time import sleep
from uuid import uuid5

from sqlalchemy import event, text

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_gateway,
    evaluation_journal,
    evaluation_lane,
    evaluation_native_routes,
    evaluation_panel_choice,
    evaluation_panel_execution,
    evaluation_panel_gates,
    evaluation_panel_start,
    evaluation_supply,
    panel_recovery_upgrade,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_intent as intent,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_recovery as recovery,
)
from game_market_intel.storage.postgresql import (
    evaluation_recovery_preview as permit,
)
from tools.verification import combined_panel_probe as books
from tools.verification import panel_execution_turn as turn
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards

_COMMANDS = {
    r.name: r.signature
    for r in (*evaluation_gateway._ROUTES, *evaluation_panel_start.ROUTES)
    if r.name in ("claim", "checkpoint", "panel_status", "authorized")
}
_COMMANDS["renew"] = intent.RENEW
ROUTES = {
    **turn._ROUTES,
    **_COMMANDS,
    **{route.name: route.signature for route in intent.ROUTES},
}
_OWNER = "gmi_auth_function_owner"
_RAW = {"no_parameters": True}


def _mirror(ddl):
    sql = turn._mirror(ddl)
    for target in ("product_jobs%ROWTYPE", "product_job_authorization_state("):
        sql = sql.replace("panel_fixture." + target, "gmi." + target)
    return sql


def _definition(sql, signature):
    return sql(
        "SELECT pg_get_functiondef(oid),pg_get_userbyid(proowner) FROM pg_proc "
        "WHERE oid=%s::regprocedure",
        ("gmi." + signature,),
    ).one()


def prepare(c, login):
    attest_offline_cli_guards()
    turn._tables(c)
    turn._commands(c, login)
    sql = c.exec_driver_sql
    sql(
        "ALTER TABLE panel_fixture.evaluation_tickets "
        "ADD UNIQUE(ticket), ADD UNIQUE(binding)"
    )
    sql("ALTER TABLE panel_fixture.evaluation_leases ADD PRIMARY KEY(ticket)")
    sql("ALTER TABLE panel_fixture.evaluation_panel_starts ADD PRIMARY KEY(ticket)")
    sql("ALTER TABLE panel_fixture.evaluation_entries ADD UNIQUE(ticket,seq)")
    sql("GRANT INSERT ON panel_fixture.evaluation_leases TO gmi_auth_function_owner")
    # The SC166 terms mirror already owns the three synthetic source rows.
    # Lane zero never acquires a source. Keep its counters at zero.
    sql(
        "ALTER TABLE panel_fixture.research_trial_sources "
        "ADD COLUMN requests_occupied bigint NOT NULL DEFAULT 0, "
        "ADD COLUMN bytes_occupied bigint NOT NULL DEFAULT 0"
    )
    for table in ("evaluation_citation_checks", "evaluation_citation_successors"):
        sql(f"CREATE TABLE panel_fixture.{table} AS TABLE gmi.{table} WITH NO DATA")
        sql(f"GRANT SELECT ON panel_fixture.{table} TO {_OWNER}")
    for signature in (
        evaluation_lane.HEADROOM,
        evaluation_journal.CLAIM,
        evaluation_supply.RENEW,
        # PostgreSQL resolves guarded source calls even on the panel lane.
        evaluation_native_routes.PATH,
        evaluation_native_routes.STEPS,
        evaluation_actions.CHECKPOINT,
        *_COMMANDS.values(),
        evaluation_panel_start.WAKE,
    ):
        ddl, owner = _definition(sql, signature)
        internal = signature.startswith("evaluation_")
        assert owner == ("gmi_schema_owner" if internal else _OWNER)
        sql(_mirror(ddl), execution_options=_RAW)
        mirror = "panel_fixture." + signature
        sql(f"ALTER FUNCTION {mirror} OWNER TO {owner}")
        sql(f"REVOKE ALL ON FUNCTION {mirror} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION {mirror} TO {_OWNER}")
        if not internal:
            assert sql(
                "SELECT has_function_privilege(%s,%s,'EXECUTE')",
                (login, "gmi." + signature),
            ).scalar_one()
            sql(f"GRANT EXECUTE ON FUNCTION {mirror} TO {login}")


def seed(c, proof, scope, store):
    """Provide only an open empty ticket, admission snapshot and queue record."""
    t = store.ticket
    sql = c.exec_driver_sql
    sql(
        "UPDATE panel_fixture.evaluation_rosters "
        "SET research=(budget->>'research')::bigint WHERE study=%s "
        "AND research IS NULL",
        (scope.study,),
    )
    books._insert(
        c,
        {
            "evaluation_tickets": [dict(study=scope.study, **t.model_dump())],
            "model_queue": [
                dict(
                    kind="experiment",
                    operation_id=t.ticket,
                    owner_user_id=proof.owner,
                    session_id=proof.session,
                    session_policy=proof.policy_version,
                    credential_digest=proof.credential_digest,
                    state="ready",
                    deadline=t.deadline,
                )
            ],
        },
    )
    assert (
        sql(
            """INSERT INTO panel_fixture.evaluation_risk_checks
           (ticket,reason,checked,policy_id,ordinary,effective,owner_limit,site_limit,
            exposure,balances)
           SELECT t.ticket,'admit',clock_timestamp(),'synthetic-turn',14000000000,
             14000000000,14000000000,14000000000,r.review,
             panel_fixture.evaluation_balances(r.owner_id,
                 (clock_timestamp() AT TIME ZONE 'UTC')::date)
           FROM panel_fixture.evaluation_tickets t
           JOIN panel_fixture.evaluation_rosters r USING(study)
           WHERE t.ticket=%s AND t.opens<=clock_timestamp()
             AND t.stopped IS NULL AND r.owner_id=%s""",
            (t.ticket, proof.owner),
        ).rowcount
        == 1
    )


def expire(admin, ticket):
    """Use the database clock, not a shortened fixture lease or an UPDATE."""
    with admin.connect() as c:
        seconds = c.exec_driver_sql(
            "SELECT extract(epoch FROM until_at-clock_timestamp()) "
            "FROM panel_fixture.evaluation_leases WHERE ticket=%s AND fence=1",
            (ticket,),
        ).scalar_one()
    assert seconds <= 60
    if seconds > 0:
        sleep(float(seconds) + 0.02)
    with admin.connect() as c:
        assert c.exec_driver_sql(
            "SELECT until_at<clock_timestamp() FROM panel_fixture.evaluation_leases "
            "WHERE ticket=%s AND fence=1",
            (ticket,),
        ).scalar_one()


def retire(admin, cmd, scope, ticket, binding):
    """The old job dies before its first checkpoint. No start can be replayed."""
    agent = uuid5(ticket, "original")
    first = cmd("claim", ticket, binding, agent)
    assert first["fence"] == 1 and first["head"] == binding
    print("synthetic-recovery", "wait_sc168_first_lease", flush=True)
    expire(admin, ticket)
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
    return stop


def _check_closed(c, seal, decision):
    def redirect(conn, cursor, statement, params, context, many):
        sql = _local(statement)
        for key in ("recovery_seal", "recovery_decision"):
            sql = sql.replace("'panel_fixture." + key + "'", "'gmi." + key + "'")
        return sql, params

    event.listen(c, "before_cursor_execute", redirect, retval=True)
    try:
        panel_recovery_upgrade._closed(c, seal, decision)
    finally:
        event.remove(c, "before_cursor_execute", redirect)


def _replace(c):
    sql = c.exec_driver_sql
    for signature, transform in (
        (evaluation_panel_gates.PRIOR, recovery.prior),
        (evaluation_actions.RESERVE, recovery.reserve),
        (intent.CLAIM, intent.claim),
        (intent.RENEW, intent.renew),
        (intent.ACCEPT, intent.accept),
    ):
        # Apply all upgrade transforms before redirecting the original DDL.
        ddl, _ = _definition(sql, signature)
        if signature == evaluation_panel_gates.PRIOR:
            ddl = evaluation_panel_execution.prior(evaluation_panel_choice.prior(ddl))
        if signature == evaluation_actions.RESERVE:
            ddl = evaluation_panel_execution.reserve(
                evaluation_panel_choice.reserve(ddl)
            )
        sql(_mirror(transform(ddl)), execution_options=_RAW)


def upgrade(c, login, seal, decision, preview):
    """Gate migration on independent old-ticket and three-book readback."""
    attest_offline_cli_guards()
    sql = c.exec_driver_sql
    before = books._books(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    _check_closed(c, seal, decision)
    sql("RESET ROLE")
    proof, marker, _ = recovery.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    gateway, revoke, _ = permit.gateway().partition(
        f"REVOKE ALL ON FUNCTION gmi.{permit.READ}"
    )
    assert marker and revoke
    for source in (
        recovery.ISOLATED,
        recovery.STORAGE,
        permit.STORAGE,
        recovery.link(),
        proof,
        recovery.custody(),
        gateway,
    ):
        sql(_local(source), execution_options=_RAW)
    _replace(c)
    sql(_local(intent.STORAGE), execution_options=_RAW)
    sql("ALTER TABLE panel_fixture.evaluation_panel_intents OWNER TO gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA panel_fixture TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(_mirror(intent.gateway()), execution_options=_RAW)
    sql("RESET ROLE")
    sql("REVOKE CREATE ON SCHEMA panel_fixture FROM gmi_auth_function_owner")
    assert (
        sql(
            "SELECT has_table_privilege(%s,'panel_fixture.evaluation_panel_intents',"
            "'SELECT,INSERT,UPDATE,DELETE')",
            (login,),
        ).scalar_one()
        is False
    )
    for signature in (intent.WAKE, *(route.signature for route in intent.ROUTES)):
        grants = sql(
            "SELECT has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE'),"
            "pg_get_userbyid(proowner) FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "panel_fixture." + signature),
        ).one()
        assert tuple(grants) == (True, False, _OWNER)
    preview.validate(seal, decision)
    params = dict(**asdict(preview), old_seal=seal, decision=decision)
    assert c.execute(text(_local(permit.INSERT)), params).rowcount == 1
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    assert c.execute(text("SELECT " + _local(permit.ADMITTED)), params).scalar_one()
    sql("RESET ROLE")
    assert books._books(c) == before
    sql("UPDATE panel_fixture.product_queue_control SET accepting=true,claiming=true")
    sql("UPDATE panel_fixture.research_cost_control SET enabled=true")
    return tuple(
        panel_recovery_upgrade.Preview(*row)
        for row in sql(
            "SELECT owner_id,study,seal,release,ticket,history_pin,projection_pin,"
            "ledger_pin,cutoff FROM panel_fixture.evaluation_panel_preview "
            "WHERE singleton IN (1,2,3) ORDER BY singleton"
        )
    )
