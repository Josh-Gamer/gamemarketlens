"""SC166 role probe on an isolated PG18 mirror after the real migration.

The synthetic predecessor stopped before dispatch. Exercise the real link
and authenticated research gate. Only closed_probe continues to an offline
R5 settlement in the same isolated schema for the SC167 upgrade check.
"""

import json
from dataclasses import asdict, replace
from datetime import timedelta
from functools import partial
from time import sleep
from uuid import UUID, uuid5

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CITATION_FEE,
    ORDERED_FEES,
    R2_LIMIT,
    UNIT,
    ExcludedReview,
)
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql import (
    evaluation_panel_choice as choice,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_markers,
    evaluation_terms,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_preview as preview,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_replacement as replacement,
)
from game_market_intel.storage.postgresql.evaluation_store import Scope
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.replacement_panel_upgrade import (
    CONTRACT,
    Preview,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import citation_panel_probe as prior
from tools.verification import combined_panel_probe as previous
from tools.verification import independent_panel_role_probe as roles
from tools.verification.citation_panel_fixture import _PRIOR, _projection, citation_rows
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _SPENT, _local


def _before(c, login, old, ticket, *, epoch=None):
    """Build the retired SC165 case without relying on any SC166 object."""
    fourth, _, ledger, original = prior._closed(c, login, old, ticket, epoch=epoch)
    previous._function(c, login, prior.SIGNATURE, prior.OBSERVED)
    sql = c.exec_driver_sql
    start = (
        sql("SELECT clock_timestamp()-interval '2 seconds'").scalar_one()
        if epoch is None
        else epoch + timedelta(hours=9)
    )
    plan = _projection(original, uuid5(fourth.study, "citation"), start, CITATION)
    scope, task = prior._register(c, fourth, plan, _digest("retired-history"), r5=True)
    end = plan.registration.order.closes
    checked = start + timedelta(milliseconds=100)
    closed = start + timedelta(milliseconds=200)
    balances = sql(
        "SELECT panel_fixture.evaluation_balances(%s,%s)",
        (scope.owner, start.date()),
    ).scalar_one()
    assert closed < end
    previous._insert(
        c,
        {
            "evaluation_tickets": [
                dict(
                    study=scope.study,
                    ticket=task,
                    lane=0,
                    opens=start,
                    deadline=end,
                    binding=_digest("retired-ticket"),
                    stopped=closed,
                )
            ],
            "evaluation_risk_checks": [
                dict(
                    ticket=task,
                    reason="admit",
                    checked=checked,
                    exposure=R2_LIMIT,
                    balances=balances,
                )
            ],
            "evaluation_decisions": [dict(study=scope.study, lane=-2, decided=closed)],
            "model_queue": [
                dict(
                    kind="experiment",
                    operation_id=task,
                    owner_user_id=scope.owner,
                    state="cancelled",
                    deadline=end,
                    finished_at=closed,
                )
            ],
        },
    )
    for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
        result = sql(
            f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s "
            f"WHERE study=%s AND {field} IS NULL",
            (closed, scope.study),
        )
        assert result.rowcount == 1
    result = sql(
        "UPDATE panel_fixture.evaluation_panel_r2 SET projection_pin=%s "
        "WHERE singleton=4 AND study=%s AND ticket=%s",
        (_digest("retired-projection"), scope.study, task),
    )
    assert result.rowcount == 1
    return scope, task, ledger, original


# Synthetic terms supply only the trial columns the actual SQL projects.
# Login, password checks and membership still use the isolated gmi account.
_TERMS = """
CREATE TABLE panel_fixture.private_research_members AS
    SELECT owner_id AS owner_user_id,trial_id,true AS enabled,
        'until_manual_deletion'::text AS report_retention
    FROM panel_fixture.evaluation_plans JOIN panel_fixture.evaluation_panel_r2
        USING(study,owner_id) WHERE singleton=4;
CREATE TABLE panel_fixture.research_trials AS
    SELECT trial_id,true AS private_enabled,false AS closed,
        '[{"stream":"igdb"},{"stream":"steam_store"},{"stream":"steam_reviews"},
          {"stream":"itad"}]'::jsonb AS private_use_versions
    FROM panel_fixture.private_research_members;
CREATE TABLE panel_fixture.research_trial_sources AS
    SELECT trial_id,provider,0 AS request_limit,0 AS byte_limit,
        'synthetic'::text AS account_reference,
        '{"overage_exposure":false,"incremental_spend_ceiling":0,
          "plan":"synthetic","approval_reference":"isolated"}'::jsonb
            AS permission_snapshot
    FROM panel_fixture.research_trials CROSS JOIN
        unnest(ARRAY['igdb','steam','itad']) provider;
UPDATE panel_fixture.research_cost_owners SET eligible=true;
GRANT SELECT ON panel_fixture.private_research_members,panel_fixture.research_trials,
    panel_fixture.research_trial_sources TO gmi_auth_function_owner;
"""


def _install(c, login, old, ticket, *, epoch=None):
    scope, retired, ledger, original = _before(c, login, old, ticket, epoch=epoch)
    sql = c.exec_driver_sql
    sql(_TERMS)
    sql(
        "CREATE TABLE panel_fixture.evaluation_panel_preview "
        "(LIKE gmi.evaluation_panel_preview INCLUDING ALL); "
        "GRANT SELECT ON panel_fixture.evaluation_panel_preview "
        "TO gmi_auth_function_owner"
    )
    private_link = evaluation_panel_markers._LINK
    for signature in (evaluation_terms.READ, preview.READ, private_link):
        ddl, access, operator = sql(
            "SELECT pg_get_functiondef(oid),has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE') "
            "FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "gmi." + signature),
        ).one()
        assert not operator and access == (signature != evaluation_panel_markers._LINK)
        ddl = _local(ddl)
        if signature == evaluation_terms.READ:
            for name in ("password_business_guard(", "private_research_member("):
                ddl = replace_once(ddl, "panel_fixture." + name, "gmi." + name)
        if signature == preview.READ:
            assert _local(preview._authority()) in ddl
            assert "cell_packet" not in ddl and "cell_response" not in ddl
        sql(ddl, execution_options={"no_parameters": True})
        fn = "panel_fixture." + signature
        sql(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        if signature == evaluation_panel_markers._LINK:
            sql(f"GRANT EXECUTE ON FUNCTION {fn} TO gmi_auth_function_owner")
        else:
            sql(f"ALTER FUNCTION {fn} OWNER TO gmi_auth_function_owner")
    sql(f"GRANT EXECUTE ON FUNCTION panel_fixture.{preview.READ} TO {login}")
    return scope, retired, (ledger, original)


def _prove(c, old, grant, decision):
    bindings = dict(**asdict(grant), old_seal=old.seal, decision=decision)
    grant.validate(old.seal, decision)
    assert c.execute(text(_local(preview.INSERT)), bindings).rowcount == 1
    sql = c.exec_driver_sql
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SET LOCAL timezone='UTC'; SET LOCAL datestyle='ISO, MDY'; SET LOCAL jit=off")
    sql("SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4")
    closed = text("SELECT " + _local(replacement.CLOSED))
    admitted = text("SELECT " + _local(preview.ADMITTED))
    evidence = dict(seal=old.seal, decision=decision)
    assert c.execute(closed, evidence).scalar_one() is True
    assert c.execute(admitted, bindings).scalar_one() is True
    for key in evidence:
        wrong = evidence | {key: _digest("other")}
        assert c.execute(closed, wrong).scalar_one() is False
    sql("RESET ROLE")


def _redirect(conn, cursor, statement, parameters, context, executemany):
    prefix = "SELECT * FROM gmi.study_panel_preview("
    assert not executemany and statement.startswith(prefix)
    return replace_once(statement, prefix, _local(prefix)), parameters


def _preview(c, proof, gateway, grant, *, bodies=False, projection=None):
    factory = AuthenticatedPostgresqlSessionFactory(
        sessionmaker(bind=c, expire_on_commit=False)
    )
    scope = Scope(grant.owner, grant.study, grant.seal, grant.release)
    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=proof.owner, revalidate=gateway.ensure
        ) as tx,
    ):
        sql = c.exec_driver_sql
        row = sql(
            "SELECT current_user,session_user,pg_current_xact_id_if_assigned(),"
            "has_table_privilege(current_user,'gmi.evaluation_panel_preview','SELECT'),"
            "has_table_privilege(current_user,'panel_fixture.evaluation_panel_preview',"
            "'SELECT')"
        ).one()
        user = c.engine.url.username
        assert tuple(row) == (user, user, None, False, False)
        event.listen(c, "before_cursor_execute", _redirect, retval=True)
        try:
            return tx.evaluation.panel_research(
                scope,
                grant.task,
                grant.history,
                grant.projection if projection is None else projection,
                grant.ledger,
                bodies=bodies,
                preview=True,
            )
        finally:
            event.remove(c, "before_cursor_execute", _redirect)


def _reject(read, reason="No preview authority"):
    try:
        read()
    except DBAPIError as exc:
        if exc.orig.sqlstate != "P0001" or exc.orig.diag.message_primary != reason:
            raise
    else:
        raise AssertionError("Unprivileged preview succeeded.")


def _balances(c, *, same_day=False):
    held = c.exec_driver_sql(
        "SELECT panel_fixture.evaluation_balances(owner_id,account_day) "
        "FROM panel_fixture.evaluation_panel_isolations"
    ).scalar_one()
    account = [UNIT, _SPENT + _PRIOR + sum(ORDERED_FEES), 0, 0]
    daily = account[:3] if same_day else [UNIT, _SPENT, 0]
    assert held == [account, account, daily]
    for name in ("leases", "panel_starts", "entries", "positions"):
        assert not c.exec_driver_sql(
            f"SELECT EXISTS (SELECT FROM panel_fixture.evaluation_{name} e "
            "JOIN panel_fixture.evaluation_panel_r2 g USING(ticket) "
            "WHERE g.singleton>=4)"
        ).scalar_one()
    return previous._books(c)


def _enroll(c, grant, original, *, archived=None):
    """Seed a separate registration. Only the installed link may create row 5."""
    sql = c.exec_driver_sql
    study = uuid5(grant.study, "execution")
    start = archived or sql("SELECT clock_timestamp()").scalar_one()
    plan = _projection(original, study, start, CITATION)
    reg = plan.registration
    order = reg.order
    end = order.closes
    assert reg.deployment == grant.release
    first, second = markers(reg)
    task = uuid5(study, "new-ticket")
    target = dict(study=study, owner_id=grant.owner, trial_id=reg.trial, deadline=end)
    mandate = dict(**target, scope=reg.scope, seal=reg.seal)
    budget = reg.budget.model_dump(mode="json")
    previous._insert(
        c,
        {
            "evaluation_mandates": [dict(**mandate, budget=budget)],
            "evaluation_plans": [mandate],
            "evaluation_packets": [dict(study=study, packet=reg.pack())],
            "evaluation_rosters": [
                dict(
                    **target,
                    opens=start,
                    samples=reg.budget.samples,
                    approval=order.approval,
                    budget=budget,
                    review=R2_LIMIT,
                )
            ],
            "evaluation_decisions": [
                dict(study=study, lane=i, decided=start) for i in (-1, 0)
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
                    opens=start,
                    stopped_at=start,
                )
                for t in order.selections
            ],
        },
    )
    link = text(
        "SELECT panel_fixture.evaluation_panel_link("
        "owner_id,:study,:task,old_study,old_task,:seal,:release,:approval,"
        ":history,:projection,:deadline,:ledger,research_paid) "
        "FROM panel_fixture.evaluation_panel_r2 WHERE singleton=4"
    )
    params = dict(
        study=study,
        task=task,
        seal=reg.seal,
        release=reg.deployment,
        approval=order.approval,
        history=roles._HISTORY,
        projection=roles._PROJECTION,
        deadline=end,
        ledger=grant.ledger,
    )
    count = "SELECT count(*) FROM panel_fixture.evaluation_panel_r2 WHERE singleton=5"
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for key in ("study", "task", "seal", "history", "projection"):
        c.execute(link, params | {key: getattr(grant, key)}).one()
        assert sql(count).scalar_one() == 0
    c.execute(link, params).one()
    assert sql(count).scalar_one() == 1
    sql("RESET ROLE")
    sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first.ticket, second.ticket, start),
    )
    return Scope(grant.owner, study, reg.seal, reg.deployment), task


def close_fifth(admin, active, ticket, original, fresh):
    """Settle the R5 position in the isolated SC166 fixture, then read it back."""
    assert __debug__ and original.synthetic and admin.url.host == "127.0.0.1"
    research = tuple(r for r in fresh if not r[0].startswith("cell_"))
    frames = tuple(r for r in fresh if r[0] in ("cell_request", "cell_response"))
    stamp, _, _, _ = _split(research)
    ordered = stamp.prior_ordered
    assert ordered and stamp.prior_citation is None
    return _settle(admin, active, ticket, original, ordered, frames, same_day=False)


def _settle(admin, active, ticket, original, ordered, frames, *, same_day):
    assert __debug__ and original.synthetic and admin.url.host == "127.0.0.1"
    with admin.connect() as c:
        opened, history = c.exec_driver_sql(
            "SELECT r.opens,g.history_pin FROM panel_fixture.evaluation_panel_r2 g "
            "JOIN panel_fixture.evaluation_rosters r USING(study) "
            "WHERE g.singleton=5 AND g.study=%s AND g.ticket=%s AND g.owner_id=%s "
            "AND g.seal=%s AND g.release=%s AND r.stopped IS NULL",
            (active.study, ticket, active.owner, active.seal, active.release),
        ).one()
    rows = citation_rows(
        original,
        active.study,
        opened,
        ticket,
        history,
        ordered,
        frames,
        same_day=same_day,
    )
    closed = rows["evaluation_decisions"][0]["decided"]
    reserve, settle = rows["evaluation_postings"]
    day = (active.owner, reserve["account_day"])
    if not same_day:
        rows["daily_product_days"] = [
            dict(
                owner_user_id=active.owner,
                day=day[1],
                usage=dict(held_units=0, spent_units=CITATION_FEE, assessed_units=0),
            )
        ]
    # The synthetic ticket starts one second after enrollment. Do not write a
    # future closure even if both authenticated reads finish unusually quickly.
    with admin.connect() as c:
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    if now < closed:
        assert closed - now < timedelta(seconds=2)
        sleep((closed - now).total_seconds())
    balance = "SELECT panel_fixture.evaluation_balances(%s,%s)"
    with admin.begin() as c:
        sql = c.exec_driver_sql
        assert sql("SELECT clock_timestamp()>=%s", (closed,)).scalar_one()
        before = sql(balance, day).scalar_one()
        assert before == json.loads(json.dumps(reserve["prior"]))
        previous._insert(c, rows)
        if same_day:
            updated = sql(
                "UPDATE panel_fixture.daily_product_days SET usage=jsonb_set("
                "usage,'{spent_units}',to_jsonb((usage->>'spent_units')::bigint+%s)) "
                "WHERE owner_user_id=%s AND day=%s",
                (CITATION_FEE, *day),
            )
            assert updated.rowcount == 1
        for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
            result = sql(
                f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s "
                f"WHERE study=%s AND {field} IS NULL",
                (closed, active.study),
            )
            assert result.rowcount == 1
        for table in ("research_cost_owners", "research_cost_control"):
            result = sql(
                f"UPDATE panel_fixture.{table} SET spent_units=spent_units+%s",
                (CITATION_FEE,),
            )
            assert result.rowcount == 1

    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        sql("SET LOCAL timezone='UTC'; SET LOCAL datestyle='ISO, MDY'")
        sql("SET LOCAL jit=off")
        sql("SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4")
        after = sql(balance, day).scalar_one()
        assert after == json.loads(json.dumps(settle["balances"]))
        account = [UNIT, _SPENT + _PRIOR + sum(ORDERED_FEES) + CITATION_FEE, 0, 0]
        daily = account[:3] if same_day else [0, CITATION_FEE, 0]
        assert after == [account, account, daily]
        data = sql(
            "SELECT (" + _local(choice.OBSERVED) + ") FROM "
            "(SELECT owner_id AS who,old_study AS origin_study,old_task AS origin_task "
            "FROM panel_fixture.evaluation_panel_r2 WHERE singleton=5) pins"
        ).scalar_one()
        excluded = ExcludedReview.model_validate_json(json.dumps(data))
        assert excluded.study == active.study and excluded.seal == active.seal
        assert excluded.ticket == ticket and excluded.closed == closed
        assert excluded.operation == uuid5(ticket, "blind-v1/4")
        assert excluded.paid == CITATION_FEE
        query = text("SELECT " + _local(choice.CLOSED))
        params = dict(seal=active.seal, decision=excluded.decision)
        assert c.execute(query, params).scalar_one() is True
    return ordered, excluded


def _exercise(resources, task, proof, gateway, old, retired, details, *, follow=None):
    admin, runtime = resources[:2]
    ledger, original = details
    with admin.begin() as c:
        before = _balances(c)
        info, history, pointers = prior._facts(c, old)
        assert history is False and pointers is True
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        grant = Preview(
            old.owner,
            uuid5(task, "preview"),
            _digest("preview"),
            old.release,
            uuid5(task, "preview-ticket"),
            _digest("preview-history"),
            _digest("preview-projection"),
            ledger,
            now + timedelta(minutes=10),
        )
        _prove(c, old, grant, info["decision"])
    engine = runtime.authenticated_engine
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit

        def no_session():
            with a.begin():
                a.execute(
                    text(
                        "SELECT count(*) FROM panel_fixture.study_panel_preview("
                        ":owner,:study,:seal,:release,:task,:history,"
                        ":projection,:ledger,true)"
                    ),
                    asdict(grant),
                ).one()

        def read(candidate=grant):
            return _preview(a, proof, gateway, candidate, bodies=True)

        _reject(no_session)
        rows = read()
        stamp, first, second, accounts = _split(rows)
        assert stamp.prior_ordered and stamp.prior_ordered.decision == info["decision"]
        assert stamp.paid == _SPENT and len(accounts) == 50
        assert all(r[1] != 0 for r in (*first, *second))
        assert not any(r[0].startswith("cell_") for r in rows)
        digest = _fingerprint(rows, bodies=True)
        check = _preview(b, proof, gateway, grant)
        assert _fingerprint(check, bodies=False) == digest
        for key, wrong in (
            ("study", old.study),
            ("task", retired),
            ("seal", old.seal),
            ("release", "b" * 40),
            ("ledger", _digest("foreign")),
            ("history", roles._HISTORY),
            ("projection", roles._PROJECTION),
        ):
            _reject(lambda: read(replace(grant, **{key: wrong})))
        with admin.begin() as c:
            c.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
            _reject(read, "Enrollment in progress")
        for table, change, restore, reason in (
            (
                "designated_test_accounts",
                "enabled=false",
                "enabled=true",
                "No preview authority",
            ),
            (
                "model_queue",
                "state='ready' WHERE operation_id=%s",
                "state='cancelled' WHERE operation_id=%s",
                "Unverified prior panel",
            ),
            (
                "evaluation_panel_preview",
                "born=born-interval '1 day',cutoff=cutoff-interval '1 day'",
                "born=born+interval '1 day',cutoff=cutoff+interval '1 day'",
                "No preview authority",
            ),
        ):
            args = (retired,) if table == "model_queue" else ()
            with admin.begin() as c:
                query = f"UPDATE panel_fixture.{table} SET "
                assert c.exec_driver_sql(query + change, args).rowcount == 1
            _reject(read, reason)
            with admin.begin() as c:
                assert c.exec_driver_sql(query + restore, args).rowcount == 1
        assert _fingerprint(_preview(b, proof, gateway, grant), bodies=False) == digest
        with admin.begin() as c:
            assert _balances(c) == before
            active, ticket = _enroll(c, grant, original)
        _reject(read)
        fresh = roles._read(a, proof, gateway, active, ticket, ledger, bodies=True)
        prior._check_cell(fresh, stamp.prior_ordered, uuid5(task, "operation"))
        research = tuple(r for r in fresh if not r[0].startswith("cell_"))
        assert _fingerprint(research, bodies=True) == digest
        final = roles._read(b, proof, gateway, active, ticket, ledger)
        assert _fingerprint(final, bodies=False) == _fingerprint(fresh, bodies=True)
    with admin.begin() as c:
        after = _balances(c)
        # Only the panel enrollment may have changed.
        assert before[:7] == after[:7] and before[8:] == after[8:]
        assert before[7] != after[7]
    if follow is not None:
        ordered, excluded = close_fifth(admin, active, ticket, original, fresh)
        details = ledger, original, ordered, excluded
        return follow(resources, task, proof, gateway, active, ticket, details)
    return {
        "authenticated_connections": 2,
        "closed_predecessor": 1,
        "research_rows": 49,
        "balance_books": 3,
        "preview_ballot_bodies": 0,
        "preview_pin_rejections": 7,
        "preview_caller_rejections": 2,
        "preview_expired_rejections": 1,
        "preview_identity_reuse_rejections": 5,
        "successor_inherited_reviews": 3,
        "new_dispatches": 0,
    }


def closed_probe(
    resources, task: UUID, proof: BusinessSessionAuthorization, gateway, follow
):
    """Continue inside the guarded SC166 mirror before its automatic cleanup."""
    return roles._run(
        resources,
        task,
        proof,
        gateway,
        contract=CONTRACT,
        install=_install,
        exercise=partial(_exercise, follow=follow),
        seed_opened=prior.SEED_OPENED,
    )


def probe(resources, task: UUID, proof: BusinessSessionAuthorization, gateway):
    """Check the unstarted registration without settling any new review."""
    return closed_probe(resources, task, proof, gateway, None)
