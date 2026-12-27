"""SC172 synthetic continuation of the full SC171 role mirror.

Use follow as the callback of panel_execution_probe.probe. The SC171
contact is confirmed, never sent. The next exercise receives an unstarted
SC172 queue after preview, enrollment, authorization and lane entry.
"""

from dataclasses import replace
from datetime import timedelta
from functools import partial
from types import SimpleNamespace
from uuid import uuid5

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.services.experiment_panel_queue import Queue
from game_market_intel.storage.postgresql import evaluation_panel_relay
from tools.verification import choice_panel_probe as prior
from tools.verification import independent_panel_role_probe as roles
from tools.verification import panel_blocks_mirror as blocks
from tools.verification import panel_execution_probe as execution
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_inline_admission as gates
from tools.verification import panel_inline_mirror as inline
from tools.verification import panel_inline_probe as launch
from tools.verification import panel_recovery_mirror as mirror
from tools.verification import panel_recovery_probe as recovery
from tools.verification import panel_renewal_relay as relay
from tools.verification import panel_renewal_transfer as transfer
from tools.verification import replacement_panel_probe as retired
from tools.verification.frozen_history_probe import _digest
from tools.verification.offline_isolation import attest_offline_cli_guards


def _clock(admin):
    with admin.connect() as c:
        return c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()


def _authorized(admin, proof):
    now = _clock(admin)
    if now >= proof.admission_deadline:
        raise TimeoutError("Original synthetic session expired.")
    return now


def _confirmation(admin, ticket, candidate, contact):
    """Verify the still-live SC171 reservation before withdrawing the ticket."""
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        row = sql(
            """SELECT panel_fixture.evaluation_panel_isolated(
                   g.owner_id,g.old_study,g.old_task) AS isolated,
                   k.checked,h.account_day,p.prior,p.balances,
                   panel_fixture.evaluation_balances(g.owner_id,h.account_day) AS live
               FROM panel_fixture.evaluation_panel_r2 g
               JOIN panel_fixture.evaluation_positions v ON v.ticket=g.ticket
               JOIN panel_fixture.evaluation_holds h USING(operation)
               JOIN panel_fixture.evaluation_contacts k USING(operation)
               JOIN panel_fixture.evaluation_postings p USING(operation)
               LEFT JOIN panel_fixture.evaluation_results r USING(operation)
               WHERE g.singleton=10 AND g.ticket=%s AND v.position=4 AND v.slot=27
                 AND v.operation=%s AND v.request=%s
                 AND k.contact=%s AND k.received IS NULL AND h.response_id IS NULL
                 AND h.issued<=h.dispatched AND h.dispatched<=k.checked
                 AND p.reason='reserve' AND p.account_day=h.account_day
                 AND p.held_change=%s AND p.spent_change=0 AND r.operation IS NULL""",
            (ticket, candidate.operation, candidate.checksum, contact, UNIT),
        ).one()
        assert row.isolated and row.live == row.balances
        assert row.checked.date() == row.account_day
        count = sql(
            "SELECT count(*) FROM panel_fixture.evaluation_postings WHERE operation=%s",
            (candidate.operation,),
        ).scalar_one()
        assert count == 1
        for i, (before, after) in enumerate(zip(row.prior, row.live, strict=True)):
            assert after[:3] == [before[0] + UNIT, *before[1:3]]
            if i < 2:
                assert (before[0], before[3], after[3]) == (4 * UNIT, 0, 1)
        return row.checked


def _days(admin, owner, operations, *, production_days):
    """Read all five still-held orders before entering the SC172 transaction."""
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        rows = sql(
            """SELECT h.operation,h.account_day,
                      (h.issued AT TIME ZONE 'UTC')::date AS issued,
                      (k.checked AT TIME ZONE 'UTC')::date AS checked,
                      panel_fixture.evaluation_balances(
                          r.owner_id,h.account_day) AS live
               FROM panel_fixture.evaluation_holds h
               JOIN panel_fixture.evaluation_positions v USING(operation)
               JOIN panel_fixture.evaluation_postings p USING(operation)
               JOIN panel_fixture.evaluation_contacts k USING(operation)
               JOIN panel_fixture.evaluation_tickets t ON t.ticket=v.ticket
               JOIN panel_fixture.evaluation_rosters r ON r.study=t.study
               WHERE r.owner_id=%s AND k.ordinal=0 AND k.checked IS NOT NULL
                 AND k.received IS NULL AND h.response_id IS NULL
                 AND p.reason='reserve' AND p.account_day=h.account_day
                 AND p.held_change=%s AND p.spent_change=0
                 AND NOT EXISTS (SELECT FROM panel_fixture.evaluation_results x
                                 WHERE x.operation=h.operation)
               ORDER BY k.checked""",
            (owner, UNIT),
        ).all()
        assert len(rows) == len(set(operations)) == 5
        assert tuple(row.operation for row in rows) == operations
        days = tuple(row.account_day for row in rows)
        if production_days:
            today = sql(
                "SELECT (clock_timestamp() AT TIME ZONE 'UTC')::date"
            ).scalar_one()
            assert days == (today - timedelta(days=1),) * 2 + (today,) * 3
        else:
            assert days[0] < days[1] and len(set(days[1:])) == 1
        for row in rows:
            assert row.issued == row.checked == row.account_day
            account, site, daily = row.live
            assert account == site and account[0] == 5 * UNIT and account[3] == 1
            assert daily[0] == days.count(row.account_day) * UNIT
        return days


def _assessments(admin, owner, operations, days):
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        rows = sql(
            """SELECT i.operation,i.account_day,a.units,
                      panel_fixture.evaluation_balances(
                          i.owner_id,i.account_day) AS live,
                      panel_fixture.evaluation_panel_isolated(
                          i.owner_id,i.study,i.ticket) AS isolated
               FROM panel_fixture.evaluation_panel_isolations i
               JOIN panel_fixture.evaluation_panel_assessments a
                   USING(singleton,owner_id,operation,account_day)
               WHERE i.owner_id=%s ORDER BY i.singleton""",
            (owner,),
        ).all()
        assert len(rows) == 5 and rows[0].isolated
        assert tuple(r.operation for r in rows) == operations
        assert tuple(r.account_day for r in rows) == days
        for row in rows:
            assert row.units == UNIT
            account, site, daily = row.live
            for book in (account, site):
                assert book[0] == book[3] == 0 and book[2] >= 5 * UNIT
            assert daily[0] == 0 and daily[2] >= UNIT * days.count(row.account_day)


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
    fourth,
    checkpoint,
    *,
    verified,
    verify_again,
    runtime,
    task,
    gateway,
    details,
    exercise,
    production_days,
):
    attest_offline_cli_guards()
    engine = runtime.authenticated_engine
    operator = runtime.operator_engine
    ledger, original, ordered, excluded, unknown, _ = details
    assert __debug__ and original.synthetic and panel.synthetic and policy.synthetic
    assert panel.blocks and not panel.inline
    assert engine.url.host == admin.url.host == operator.url.host == "127.0.0.1"
    assert engine.url.database == admin.url.database == operator.url.database
    assert _fingerprint(verified, bodies=False) == _fingerprint(
        verify_again(), bodies=False
    )
    previous_rows = tuple(r for r in verified if not r[0].startswith("cell_"))
    before, _, _, _ = _split(previous_rows)
    assert before.prior_inline == fourth and before.prior_blocks is None
    assert before.prior_launch and before.prior_choice == unknown
    _authorized(admin, proof)
    _, contact = launch._launch(
        reader, cmd, previous, proof, panel, store, policy, candidate
    )
    checked = _confirmation(admin, previous.ticket, candidate, contact)
    print("synthetic-renewal", "retiring_sc171_using_inline_wait", flush=True)
    inline.retire(admin, previous.scope, previous.ticket, candidate.operation)
    grant = execution._grant(
        task, proof.owner, ledger, _authorized(admin, proof), "preview-seven", "3" * 40
    )
    seal = previous.scope.seal
    decision = _digest("independent-renewal-decision")
    operations = (
        uuid5(task, "operation"),
        unknown.operation,
        before.prior_launch.operation,
        fourth.operation,
        candidate.operation,
    )
    days = _days(admin, proof.owner, operations, production_days=production_days)
    witness = relay.create()
    old = transfer._upgrade(
        admin,
        engine.url.username,
        seal,
        decision,
        candidate.operation,
        grant,
        witness,
        production_days=production_days,
    )
    assert len(old) == 6
    _assessments(admin, proof.owner, operations, days)
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        for obsolete in old:
            retired._reject(partial(retired._preview, a, proof, gateway, obsolete))
        now = _authorized(admin, proof)
        preview = retired._preview(a, proof, gateway, grant, bodies=True)
        stamp, _, _, accounts = _split(preview)
        assert stamp.prior_ordered == ordered and stamp.prior_citation == excluded
        assert stamp.prior_choice == unknown and stamp.prior_inline == fourth
        assert stamp.prior_launch == before.prior_launch
        fifth = stamp.prior_blocks
        assert len(accounts) == 50 and fifth and fifth.held == UNIT
        assert fifth.operation == candidate.operation and fifth.checked == checked
        assert fifth.study == previous.scope.study and fifth.ticket == previous.ticket
        assert fifth.seal == seal and fifth.decision == decision
        assert fifth.request == candidate.checksum and fifth.pin == candidate.proof
        assert fifth.binding == panel.key
        digest = _fingerprint(preview, bodies=True)
        blocks._preview_check(
            admin,
            partial(retired._preview, b, proof, gateway),
            grant,
            original,
            now,
            policy,
            digest,
            renewed=True,
            admission_deadline=proof.admission_deadline,
        )
        _authorized(admin, proof)
        with admin.begin() as c:
            scope, key, pin, projected = blocks._enroll(
                c, original, grant, old, renewed=True
            )
        permission = blocks._control(operator, scope, key, projected.registration)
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

    draw = "independent-renewal"
    active = replace(
        projected.build(), opened=_clock(admin), execution=_digest(draw), blocks=True
    )
    seeded = SimpleNamespace(build=lambda: active)
    resumed, journal, _ = recovery._fixture(
        original, seeded, key, ordered, frames, draw
    )
    assert resumed.blocks and not resumed.inline
    assert resumed.execution != panel.execution and resumed.key != panel.key
    assert resumed.allocation() != panel.allocation()
    next_vote = prior._inherit(
        frames, original, seeded, key, ordered, excluded, execution=_digest(draw)
    )
    for earlier in (unknown, before.prior_launch, fourth, fifth):
        assert next_vote.operation not in earlier.identities
        assert not {next_vote.proof, next_vote.checksum} & earlier.pins
    _authorized(admin, proof)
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
    route = evaluation_panel_relay.ROUTE
    command = partial(
        turn._command,
        engine,
        proof,
        gateway,
        scope,
        routes=mirror.ROUTES | {route.name: route.signature},
    )
    assert command("panel_pending", key, resumed.key, pin, queue.deadline) == "absent"
    assert _fingerprint(read_again(), bodies=False) == expected
    _assessments(admin, proof.owner, operations, days)
    _authorized(admin, proof)
    if exercise is None:
        return {}
    # Restrict the ephemeral witness to the dedicated failure-channel exercise.
    extra = {}
    if exercise is relay.exercise:
        extra.update(operator=operator, witness=witness)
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
        fifth,
        checkpoint,
        verified=final,
        verify_again=read_again,
        **extra,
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
    production_days=False,
):
    """Preserve each earlier exercise and hand an entered SC172 task onward."""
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
        production_days=production_days,
    )
    receipts = blocks.follow(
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
    assert receipts["preview_slots"] == 6 and receipts["isolated_contacts"] == 4
    return receipts | {
        "preview_slots": 7,
        "isolated_contacts": 5,
        "retained_units": 0,
        "assessed_units": 5 * UNIT,
        "sc171_unknown_confirmations": 1,
        "renewal_prior_previews_refused": 6,
        "renewal_preview_units": 11,
        "renewal_preview_orientations": 66,
        "renewal_gateway_admissions": 2,
        "renewal_gateway_wrong_bindings": 2,
        "renewal_first_day_contacts": 2 if production_days else 1,
        "renewal_second_day_contacts": 3 if production_days else 4,
    }
