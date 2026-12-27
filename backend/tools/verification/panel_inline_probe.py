"""SC170. Three quarantined histories then one isolated inline R6 worker.

Pass follow to panel_execution_probe.probe in a fresh PG18 synthetic mirror.
The first SC169 transfer is confirmed but has no result. The only SC170
response comes from a local synthetic model. Never launch a live request.
"""

import json
from dataclasses import replace
from functools import partial
from types import SimpleNamespace
from uuid import uuid5

from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_panel
from game_market_intel.services.experiment_bridge import Lease
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.services.experiment_panel_queue import Queue
from tools.verification import choice_panel_probe as prior
from tools.verification import independent_panel_role_probe as roles
from tools.verification import panel_execution_probe as execution
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_inline_admission as gates
from tools.verification import panel_inline_mirror as inline
from tools.verification import panel_recovery_mirror as mirror
from tools.verification import panel_recovery_probe as recovery
from tools.verification import replacement_panel_probe as retired
from tools.verification.frozen_history_probe import _digest
from tools.verification.offline_isolation import attest_offline_cli_guards


def read_turn(admin, ticket, proposal, unknown, *, paid=None, slot=9):
    """Another login checks the three protected liabilities and the current books."""
    attest_offline_cli_guards()
    assert __debug__ and slot == 9 and admin.url.host == "127.0.0.1"
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        row = sql(
            "SELECT panel_fixture.evaluation_panel_isolated("
            "g.owner_id,g.old_study,g.old_task) AS isolated,"
            "panel_fixture.evaluation_panel_prior(g.owner_id,g.study,g.ticket) AS old,"
            "panel_fixture.evaluation_launch_unknown(g.owner_id,g.old_study,g.old_task)"
            " AS third,i.operation AS first,p.account_day,p.prior,p.balances,"
            "panel_fixture.evaluation_balances(g.owner_id,p.account_day) AS current,"
            "h.issued,h.dispatched,h.response_id,r.state,r.consumed "
            "FROM panel_fixture.evaluation_panel_r2 g "
            "JOIN panel_fixture.evaluation_panel_isolations i ON i.singleton=1 "
            "AND i.owner_id=g.owner_id AND i.ticket=g.old_task "
            "JOIN panel_fixture.evaluation_positions v ON v.ticket=g.ticket "
            "JOIN panel_fixture.evaluation_holds h ON h.operation=v.operation "
            "JOIN panel_fixture.evaluation_postings p ON p.operation=v.operation "
            "LEFT JOIN panel_fixture.evaluation_results r ON r.operation=v.operation "
            "WHERE g.singleton=%s AND g.ticket=%s AND v.operation=%s "
            "AND v.position=%s AND v.request=%s AND p.reason='reserve'",
            (
                slot,
                ticket,
                proposal.operation,
                proposal.position,
                proposal.checksum,
            ),
        ).one()
        assert row.isolated and row.old == row.first
        assert row.third["decision"] == unknown.decision
        assert row.third["operation"] == str(unknown.operation)
        assert row.third["held"] == UNIT
        assert row.issued <= row.dispatched
        assert (
            sql(
                "SELECT count(*) FROM panel_fixture.evaluation_contacts "
                "WHERE operation=%s AND checked IS NOT NULL AND (received IS NULL)=%s",
                (proposal.operation, paid is None),
            ).scalar_one()
            == 1
        )
        assert sql(
            "SELECT count(*) FROM panel_fixture.evaluation_postings WHERE operation=%s",
            (proposal.operation,),
        ).scalar_one() == (1 if paid is None else 2)
        assert (
            sql(
                "SELECT count(*) FROM panel_fixture.evaluation_positions v "
                "JOIN panel_fixture.evaluation_results r USING(operation) "
                "LEFT JOIN panel_fixture.evaluation_holds h USING(operation) "
                "LEFT JOIN panel_fixture.evaluation_contacts k USING(operation) "
                "WHERE v.ticket=%s AND v.position BETWEEN 1 AND 3 "
                "AND r.state='skipped' AND h.operation IS NULL AND k.operation IS NULL",
                (ticket,),
            ).scalar_one()
            == 3
        )
        reserve = Posting(
            reason="reserve",
            account_day=row.account_day,
            held_change=UNIT,
            spent_change=0,
            prior=turn._balances(row.prior),
            balances=turn._balances(row.balances),
        )
        assert reserve.prior[0] == reserve.prior[1]
        assert reserve.prior[0][0] == 3 * UNIT and reserve.prior[0][3] == 0
        for i, (before, booked, now) in enumerate(
            zip(
                reserve.prior,
                reserve.balances,
                turn._balances(row.current),
                strict=True,
            )
        ):
            assert booked[:3] == (before[0] + UNIT, *before[1:3])
            if i < 2:
                assert booked[3] == 1 and now[3] == int(paid is None)
            if paid is None:
                assert now == booked and row.state is row.response_id is None
            else:
                assert now[:3] == (before[0], before[1] + paid, before[2])
                assert row.state == "answered" and row.consumed == paid
        entries = sql(
            "SELECT head,recorded FROM panel_fixture.evaluation_entries "
            "WHERE ticket=%s ORDER BY seq",
            (ticket,),
        ).all()
        return reserve, row.issued, row.dispatched, entries


def _launch(reader, cmd, queue, proof, panel, store, policy, candidate):
    assert panel.synthetic and policy.synthetic
    key = queue.ticket, panel.key
    pending = *key, queue.history, queue.deadline
    cursor = _digest("cursor-" + str(queue.ticket))
    launch = *key, cursor, *pending[2:], proof.admission_deadline
    assert cmd("panel_pending", *pending) == "absent"
    assert cmd("panel_launch", *launch) is True
    recovery._reject(cmd, "panel_launch", *launch)
    assert cmd("panel_pending", *pending) == "recovering"
    item = queue.intent(
        reader, panel.registration, queue.scope.release, recovery._clock
    )
    assert item and item.generation == 0 and item.cursor == cursor
    assert item.proof.session == proof.session and item.occupied_until == item.recorded
    store.agent = uuid5(queue.ticket, "worker")
    raw = cmd("panel_launch_claim", *key, store.agent, cursor, *pending[2:], 0)
    current = Lease.model_validate_json(json.dumps(raw, allow_nan=False))
    assert current.fence == 1 and current.head == store.tip
    lease = *key, store.agent, 1, current.permit
    step = experiment_panel.advance(panel, store.recover(), policy)
    assert isinstance(step, Checkpoint) and step.kind == "panel"
    head = cmd("checkpoint", *lease, store.tip, step.kind, step.proof, step.payload)
    store.mark(step)
    assert head == store.tip
    restricted = replace(proof, idle_deadline=item.until)
    result = turn._exercise(
        cmd, lease, queue.history, store, restricted, panel, policy, candidate
    )
    assert cmd("panel_pending", *pending) == "accepted"
    return result


def _successor(
    admin,
    reader,
    old_cmd,
    previous,
    proof,
    panel,
    store,
    policy,
    paid_attempt,
    unknown,
    checkpoint,
    *,
    verified,
    verify_again,
    resources,
    task,
    gateway,
    details,
    run,
    admission,
):
    attest_offline_cli_guards()
    ledger, original, ordered, excluded, earlier, _ = details
    assert __debug__ and original.synthetic and earlier == unknown
    assert not panel.inline and panel.execution
    assert _fingerprint(verified, bodies=False) == _fingerprint(
        verify_again(), bodies=False
    )
    engine = resources[1].authenticated_engine
    assert engine.url.host == admin.url.host == "127.0.0.1"
    _launch(reader, old_cmd, previous, proof, panel, store, policy, paid_attempt)
    turn._read(admin, previous.ticket, paid_attempt, unknown, slot=8)
    inline.retire(admin, previous.scope, previous.ticket, paid_attempt.operation)
    seal = previous.scope.seal
    decision = _digest("independent-inline-decision")
    if admission:
        gates.rollback(admin, seal, decision, paid_attempt.operation)
    with admin.connect() as c:
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    grant = execution._grant(
        task, previous.scope.owner, ledger, now, "preview-five", "1" * 40
    )
    old = inline.upgrade(
        admin, engine.url.username, seal, decision, paid_attempt.operation, grant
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
        assert stamp.prior_choice == unknown and len(accounts) == 50
        launch = stamp.prior_launch
        assert launch and launch.operation == paid_attempt.operation
        assert launch.study == previous.scope.study and launch.ticket == previous.ticket
        assert (
            launch.seal == seal and launch.decision == decision and launch.held == UNIT
        )
        assert (
            launch.request == paid_attempt.checksum and launch.pin == paid_attempt.proof
        )
        digest = _fingerprint(preview, bodies=True)
        check = retired._preview(b, proof, gateway, grant)
        assert _fingerprint(check, bodies=False) == digest
        with admin.begin() as c:
            scope, key, pin, projected = inline.enroll(
                c, original, grant, old, admission=admission
            )
        if admission:
            permission = gates.control(
                admin, resources[1], scope, key, projected.registration
            )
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
    draw = "independent-inline"
    active = projected.build()
    if admission:
        # Bind the ticket and both reducers to one post-approval instant.
        with admin.connect() as c:
            started = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        active = replace(active, opened=started)
    seeded = SimpleNamespace(
        build=lambda: replace(active, execution=_digest(draw), inline=True)
    )
    resumed, journal, _ = recovery._fixture(
        original, seeded, key, ordered, frames, draw
    )
    assert resumed.inline and resumed.execution != panel.execution
    candidate = prior._inherit(
        frames, original, seeded, key, ordered, excluded, execution=_digest(draw)
    )
    assert candidate.position == 4 and candidate.slot == 27
    for earlier_hold in (unknown, launch):
        assert candidate.operation not in earlier_hold.identities
        assert not {candidate.proof, candidate.checksum} & earlier_hold.pins
    if admission:
        gates.enter(admin, engine, proof, gateway, scope, journal, permission)
        assert journal.ticket.opens == resumed.opened
        assert journal.ticket.binding == resumed.key
    else:
        with admin.begin() as c:
            mirror.seed(c, proof, scope, journal)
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
    cmd = partial(turn._command, engine, proof, gateway, scope, routes=mirror.ROUTES)

    def check_again():
        with engine.connect() as connection:
            fresh = roles._read(connection, proof, gateway, *bound, **pins)
        assert _fingerprint(fresh, bodies=False) == expected
        return fresh

    metrics = {
        "preview_slots": 5,
        "isolated_contacts": 3,
        "retained_units": 3 * UNIT,
        "sc169_unknown_confirmations": 1,
        "inline_isolation_refusals": 2,
        "inline_prior_previews_refused": len(old),
    }
    if admission:
        metrics.update(
            inline_forced_rollback=1,
            inline_gateway_admissions=2,
            inline_gateway_wrong_bindings=2,
            inline_hold_counterexamples=10,
        )
    if run is not None:
        receipt = run(
            admin,
            reader,
            cmd,
            queue,
            proof,
            resumed,
            journal,
            policy,
            candidate,
            launch,
            checkpoint,
            verified=final,
            verify_again=check_again,
        )
        return receipt | metrics
    assert not checkpoint
    head, contact = _launch(
        reader, cmd, queue, proof, resumed, journal, policy, candidate
    )
    before = read_turn(admin, key, candidate, launch)
    reply = turn._answer(journal, candidate, resumed, policy, before)
    turn._settle(cmd, journal, resumed, candidate, head, contact, reply)
    after = read_turn(admin, key, candidate, launch, paid=reply.actual)
    assert after[:3] == before[:3] and after[3][:-1] == before[3]
    return metrics | {
        "synthetic_commit": 1,
        "synthetic_remaining_units": 3 * UNIT,
        "synthetic_duplicates_rejected": 1,
    }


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
    admission=False,
):
    """Set admission=True to exercise rollback and the two real admission gates."""
    attest_offline_cli_guards()
    assert __debug__ and details[1].synthetic
    assert not checkpoint or exercise is not None
    run = partial(
        _successor,
        resources=resources,
        task=task,
        gateway=gateway,
        details=details,
        run=exercise,
        admission=admission,
    )
    return recovery.follow(
        resources,
        task,
        proof,
        gateway,
        sixth,
        ticket,
        details,
        checkpoint=checkpoint,
        exercise=run,
    )
