"""SC171 synthetic PG18 continuation after SC170's first confirmed request.

Use as the follow callback of panel_execution_probe.probe in its SC166 role
mirror. No provider transport or catalog attestation takes place here.
"""

from collections import Counter
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from time import monotonic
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
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.services.experiment_panel_comparison import Comparison, attest
from game_market_intel.services.experiment_panel_preflight import measure
from game_market_intel.services.experiment_panel_queue import Queue
from game_market_intel.storage.postgresql import (
    continuation_upgrade,
    evaluation_actions,
    evaluation_blocks_isolation,
    evaluation_blocks_phase,
    evaluation_blocks_shape,
    evaluation_panel_gates,
    intake_upgrade,
    panel_blocks_upgrade,
)
from game_market_intel.storage.postgresql import evaluation_blocks_preview as permit
from game_market_intel.storage.postgresql import evaluation_panel_blocks as changes
from game_market_intel.storage.postgresql import evaluation_panel_intent as intent
from game_market_intel.storage.postgresql.evaluation_store import Scope
from tools.verification import choice_panel_probe as prior
from tools.verification import combined_panel_probe as books
from tools.verification import independent_panel_role_probe as roles
from tools.verification import panel_execution_probe as execution
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_inline_admission as gates
from tools.verification import panel_inline_mirror as inline
from tools.verification import panel_inline_probe as predecessor
from tools.verification import panel_recovery_mirror as mirror
from tools.verification import panel_recovery_probe as recovery
from tools.verification import replacement_panel_probe as retired
from tools.verification.citation_panel_fixture import _projection
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards


def _redirect(conn, cursor, statement, params, context, many):
    sql = _local(statement)
    for key in ("blocks_seal", "blocks_decision"):
        sql = sql.replace("'panel_fixture." + key + "'", "'gmi." + key + "'")
    return sql, params


def _closure(c, seal, decision, operation):
    sql = c.exec_driver_sql
    event.listen(c, "before_cursor_execute", _redirect, retval=True)
    try:
        sql("SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'")
        intake_upgrade.lock_controls(c)
        before = books._books(c)
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql(evaluation_blocks_isolation.STORAGE, execution_options=mirror._RAW)
        sql("SET LOCAL ROLE gmi_auth_function_owner")

        def refuse(pin, state):
            sql("SAVEPOINT negative")
            try:
                panel_blocks_upgrade._closed(c, pin, decision)
            except DBAPIError as exc:
                if exc.orig.sqlstate != state:
                    raise
                sql("ROLLBACK TO SAVEPOINT negative")
                sql("RELEASE SAVEPOINT negative")
            else:
                raise AssertionError("Accepted a foreign or repeated isolation.")

        refuse(_digest("wrong-blocks-origin"), "P0002")
        assert books._books(c) == before
        panel_blocks_upgrade._closed(c, seal, decision)
        assert sql(
            "SELECT operation,seal,decision_pin FROM panel_fixture."
            "evaluation_panel_isolations WHERE singleton=4"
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
        assert state[-1] == [1, 2, 3]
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
                "USING ERRCODE='P9171'; END $$"
            )
    except DBAPIError as exc:
        if not armed or exc.orig.sqlstate != "P9171":
            raise
    else:
        raise AssertionError("Missing synthetic isolation rollback.")
    assert _snapshot(reader) == before


def _gateways(c, login):
    # The SC170 admission probe already installed both real control routes.
    # Upgrade their checks in place, preserving their privileges.
    sql = c.exec_driver_sql
    prior._apply(
        c,
        login,
        inline._definition(c, evaluation_panel_gates.PRIOR),
        SimpleNamespace(
            STORAGE=changes.STORAGE,
            DEFINITION=changes.DEFINITION,
            SIGNATURE="evaluation_inline_unknown(uuid,uuid,uuid)",
            references=changes.references,
            link=changes.link,
            read=changes.read,
            custody=changes.custody,
            prior=changes.prior,
        ),
        permit,
    )
    sql(mirror._mirror(evaluation_blocks_shape.SHAPE), execution_options=mirror._RAW)
    for signature, rewrite in (
        (evaluation_actions.RESERVE, changes.reserve),
        (continuation_upgrade._MONEY, changes.holds),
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
    for ddl in (changes.startup(), evaluation_blocks_phase.DEFINITION):
        sql(mirror._mirror(ddl), execution_options=mirror._RAW)
    sql("RESET ROLE")
    sql("REVOKE CREATE ON SCHEMA panel_fixture FROM gmi_auth_function_owner")
    for signature in (
        intent.WAKE,
        evaluation_blocks_phase.READ,
        *(r.signature for r in intent.ROUTES),
    ):
        acl = sql(
            "SELECT has_function_privilege(%s,oid,'EXECUTE'),"
            "has_function_privilege('gmi_operator_runtime',oid,'EXECUTE'),"
            "pg_get_userbyid(proowner) FROM pg_proc WHERE oid=%s::regprocedure",
            (login, "panel_fixture." + signature),
        ).one()
        assert tuple(acl) == (True, False, "gmi_auth_function_owner")


def _upgrade(admin, login, seal, decision, operation, grant):
    grant.validate(seal, decision)
    params = dict(**asdict(grant), old_seal=seal, decision=decision)
    admitted = text("SELECT " + _local(permit.ADMITTED))
    with admin.connect() as reader:
        _rollback(admin, reader, seal, decision, operation)
        with admin.begin() as c:
            expected = _closure(c, seal, decision, operation)
            _gateways(c, login)
            assert c.execute(text(_local(permit.INSERT)), params).rowcount == 1
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.execute(admitted, params).scalar_one() is True
            assert books._books(c) == expected
        with reader.begin():
            sql = reader.exec_driver_sql
            sql("SET TRANSACTION READ ONLY")
            sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert books._books(reader) == expected
            assert reader.execute(admitted, params).scalar_one() is True
            rows = sql(
                """SELECT singleton,operation,seal,decision_pin,account_day,
                    panel_fixture.evaluation_balances(owner_id,account_day) AS live,
                    before_balances,after_balances,
                    panel_fixture.evaluation_panel_isolated(owner_id,study,ticket),
                    has_table_privilege(current_user,
                        'panel_fixture.evaluation_panel_isolations','INSERT')
                FROM panel_fixture.evaluation_panel_isolations ORDER BY singleton"""
            ).all()
            assert [r.singleton for r in rows] == [1, 2, 3, 4]
            assert rows[-1][:4] == (4, operation, seal, decision)
            assert [r[8] for r in rows] == [True, False, False, False]
            days = Counter(r.account_day for r in rows)
            for row in rows:
                a, b, day = row.live
                assert a == b and a[0] == 4 * UNIT and a[3] == 0 and not row[9]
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
                    "WHERE singleton BETWEEN 1 AND 5 ORDER BY singleton"
                )
            )
            assert len(old) == 5
    with admin.begin() as c:
        c.exec_driver_sql(
            "UPDATE panel_fixture.product_queue_control "
            "SET accepting=true,claiming=true"
        )
        c.exec_driver_sql("UPDATE panel_fixture.research_cost_control SET enabled=true")
    return old


def _enroll(c, original, grant, old, *, renewed=False):
    # Seed only the synthetic registration and sealed marker fixture. The
    # link itself is the restricted database call, followed by real control.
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
                    research=budget["research"],
                    review=R2_LIMIT,
                )
            ],
            "evaluation_decisions": [dict(study=study, lane=-1, decided=opened)],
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
        history=_digest("renewal-history" if renewed else "blocks-history"),
        previous=10 if renewed else 9,
        projection=plan.pin,
        deadline=order.closes,
        ledger=grant.ledger,
    )
    link = text(
        "SELECT panel_fixture.evaluation_panel_link("
        "owner_id,:study,:task,old_study,old_task,:seal,:release,:approval,"
        ":history,:projection,:deadline,:ledger,research_paid) "
        "FROM panel_fixture.evaluation_panel_r2 WHERE singleton=:previous"
    )

    def count():
        return sql(
            "SELECT count(*) FROM panel_fixture.evaluation_panel_r2 WHERE singleton=%s",
            (params["previous"] + 1,),
        ).scalar_one()

    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for blocked in (*old, grant):
        for key in ("study", "task", "seal", "history", "projection"):
            c.execute(link, params | {key: getattr(blocked, key)}).one()
            assert count() == 0
    c.execute(link, params).one()
    try:
        with c.begin_nested():
            c.execute(link, params).one()
    except DBAPIError as exc:
        if exc.orig.sqlstate != "23505":
            raise
    else:
        raise AssertionError("Duplicate registration.")
    assert count() == 1
    sql("RESET ROLE")
    sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first.ticket, second.ticket, opened),
    )
    scope = Scope(grant.owner, study, reg.seal, reg.deployment)
    return scope, task, params["history"], plan


def _control(operator, scope, ticket, packet):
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

    gates._wrong(decide, uuid5(ticket, "wrong trial"))
    assert decide(packet.trial) is True
    return permission


def _preview_check(
    admin,
    read,
    grant,
    original,
    now,
    policy,
    digest,
    *,
    renewed=False,
    admission_deadline=None,
):
    """Same restricted role and projection as the final readback, no execution."""
    until = min(grant.cutoff, now + timedelta(seconds=90))
    if renewed:
        assert admission_deadline is not None
        until = min(until, admission_deadline)
        assert datetime.now(UTC) < until
    with admin.connect() as c:
        before = books._books(c)
    projected = _projection(original, grant.study, now, CHOICE).build()
    draw = "renewal-preview" if renewed else "blocks-preview"
    sample = replace(projected, execution=_digest(draw), blocks=True)
    comparison = Comparison()
    started = monotonic()
    report = measure(sample, grant.task, policy, comparison=comparison)
    measured = monotonic()
    witness = comparison.binding(grant.projection, renewed=renewed)
    prepared = monotonic()
    assert report.summary and report.summary.pairs == 66
    if renewed:
        assert report.summary.measured_pairs == 66 and report.summary.valid_counts()
    verify = partial(
        attest,
        witness,
        clock=lambda: datetime.now(UTC),
        until=until,
    )
    verify(lambda projection: read(grant, projection=projection))
    history = read(grant)
    completed = monotonic()
    assert _fingerprint(history, bodies=False) == digest
    if renewed:
        assert datetime.now(UTC) < until
    with admin.connect() as c:
        assert books._books(c) == before
    print(
        "synthetic-renewal" if renewed else "synthetic-blocks",
        "preview_verified",
        sum(len(unit.projection().encode()) for unit in witness),
        report.summary.pairs,
        round(measured - started, 4),
        round(prepared - measured, 4),
        round(completed - prepared, 4),
        flush=True,
    )


def _next(
    admin,
    reader,
    cmd,
    previous,
    proof,
    panel,
    store,
    policy,
    candidate,
    launch,
    checkpoint,
    *,
    verified,
    verify_again,
    runtime,
    task,
    gateway,
    details,
    exercise,
):
    attest_offline_cli_guards()
    engine = runtime.authenticated_engine
    operator = runtime.operator_engine
    ledger, original, ordered, excluded, unknown, _ = details
    assert __debug__ and panel.synthetic and panel.inline and not panel.blocks
    assert engine.url.host == admin.url.host == operator.url.host == "127.0.0.1"
    assert engine.url.database == admin.url.database == operator.url.database
    assert _fingerprint(verified, bodies=False) == _fingerprint(
        verify_again(), bodies=False
    )
    predecessor._launch(reader, cmd, previous, proof, panel, store, policy, candidate)
    predecessor.read_turn(admin, previous.ticket, candidate, launch)
    print("synthetic-blocks", "retiring_sc170_using_inline_wait", flush=True)
    inline.retire(admin, previous.scope, previous.ticket, candidate.operation)
    with admin.connect() as c:
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    grant = execution._grant(task, proof.owner, ledger, now, "preview-six", "2" * 40)
    seal = previous.scope.seal
    decision = _digest("independent-blocks-decision")
    old = _upgrade(
        admin, engine.url.username, seal, decision, candidate.operation, grant
    )
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        for obsolete in old:
            retired._reject(partial(retired._preview, a, proof, gateway, obsolete))
        preview = retired._preview(a, proof, gateway, grant, bodies=True)
        stamp, _, _, accounts = _split(preview)
        assert stamp.prior_ordered == ordered and stamp.prior_citation == excluded
        assert stamp.prior_choice == unknown and stamp.prior_launch == launch
        fourth = stamp.prior_inline
        assert len(accounts) == 50 and fourth
        assert fourth.operation == candidate.operation
        assert fourth.study == previous.scope.study and fourth.ticket == previous.ticket
        assert fourth.seal == seal and fourth.decision == decision
        assert fourth.held == UNIT
        assert fourth.request == candidate.checksum and fourth.pin == candidate.proof
        digest = _fingerprint(preview, bodies=True)
        _preview_check(
            admin,
            partial(retired._preview, b, proof, gateway),
            grant,
            original,
            now,
            policy,
            digest,
        )
        with admin.begin() as c:
            scope, key, pin, projected = _enroll(c, original, grant, old)
        permission = _control(operator, scope, key, projected.registration)
        retired._reject(lambda: retired._preview(a, proof, gateway, grant))
        retired._reject(
            lambda: roles._read(
                a, proof, gateway, previous.scope, previous.ticket, ledger
            ),
            "Unapproved operation",
        )
        pins = dict(history=pin, projection=projected.pin)
        bound = scope, key, ledger
        frames = roles._read(a, proof, gateway, *bound, bodies=True, **pins)
        research = tuple(r for r in frames if not r[0].startswith("cell_"))
        assert _fingerprint(research, bodies=True) == digest
        final = roles._read(b, proof, gateway, *bound, **pins)
        expected = _fingerprint(frames, bodies=True)
        assert _fingerprint(final, bodies=False) == expected

    def read_again():
        with engine.connect() as connection:
            fresh = roles._read(connection, proof, gateway, *bound, **pins)
        assert _fingerprint(fresh, bodies=False) == expected
        return fresh

    draw = "independent-blocks"
    with admin.connect() as c:
        started = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    active = replace(
        projected.build(), opened=started, execution=_digest(draw), blocks=True
    )
    seeded = SimpleNamespace(build=lambda: active)
    resumed, journal, _ = recovery._fixture(
        original, seeded, key, ordered, frames, draw
    )
    assert resumed.blocks and not resumed.inline
    assert resumed.execution != panel.execution
    next_vote = prior._inherit(
        frames, original, seeded, key, ordered, excluded, execution=_digest(draw)
    )
    assert next_vote.position == 4 and next_vote.slot == 27
    for contact in (unknown, launch, fourth):
        assert next_vote.operation not in contact.identities
        assert not {next_vote.proof, next_vote.checksum} & contact.pins
    gates.enter(admin, engine, proof, gateway, scope, journal, permission)
    assert journal.ticket.opens == resumed.opened
    assert journal.ticket.binding == resumed.key
    packet = resumed.registration
    queue = Queue(
        scope,
        packet.trial,
        key,
        pin,
        packet.order.rules.review_protocol,
        packet.order.approval,
        packet.order.closes,
    )
    command = partial(
        turn._command, engine, proof, gateway, scope, routes=mirror.ROUTES
    )
    assert command("panel_pending", key, resumed.key, pin, queue.deadline) == "absent"
    assert _fingerprint(read_again(), bodies=False) == expected
    if exercise is None:
        return {}
    return exercise(
        admin,
        reader,
        command,
        queue,
        proof,
        resumed,
        journal,
        policy,
        next_vote,
        fourth,
        checkpoint,
        verified=final,
        verify_again=read_again,
    )


def follow(
    resources,
    task,
    proof,
    gateway,
    sixth,
    ticket,
    details,
    *,
    checkpoint=False,
    exercise=None,
    admission=True,
):
    """Run the normal SC170 controls, then return an entered, unstarted SC171 task."""
    attest_offline_cli_guards()
    if not __debug__ or not admission or not details[1].synthetic:
        raise PermissionError("Expected a synthetic admission exercise.")
    run = partial(
        _next,
        runtime=resources[1],
        task=task,
        gateway=gateway,
        details=details,
        exercise=exercise,
    )
    receipts = predecessor.follow(
        resources,
        task,
        proof,
        gateway,
        sixth,
        ticket,
        details,
        checkpoint=checkpoint,
        exercise=run,
        admission=True,
    )
    return receipts | {
        "preview_slots": 6,
        "isolated_contacts": 4,
        "retained_units": 4 * UNIT,
        "sc170_unknown_confirmations": 1,
        "blocks_prior_previews_refused": 5,
        "blocks_forced_rollback": 1,
        "blocks_isolation_refusals": 2,
        "blocks_gateway_admissions": 2,
        "blocks_gateway_wrong_bindings": 2,
    }
