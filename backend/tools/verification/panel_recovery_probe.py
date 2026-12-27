"""SC169. Reconnect and recover an unaccepted panel on the PG18 role mirror.

Run as panel_execution_probe.probe(..., panel_recovery_probe.follow). Pass
partial(follow, checkpoint=True) in a separate empty mirror for the crash
between checkpoint and acceptance. The only model reply is synthetic.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from threading import Barrier
from time import monotonic, sleep
from typing import TYPE_CHECKING
from uuid import uuid5

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.services import experiment_panel
from game_market_intel.services.experiment_bridge import Lease
from game_market_intel.services.experiment_panel_admission import _fingerprint
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_panel_queue import Queue
from game_market_intel.storage.postgresql.evaluation_panel_recovery import closure_pin
from tools.verification import choice_panel_probe as prior
from tools.verification import combined_panel_probe as books
from tools.verification import independent_panel_role_probe as roles
from tools.verification import panel_execution_probe as execution
from tools.verification import panel_execution_readback as readback
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_recovery_mirror as mirror
from tools.verification import replacement_panel_probe as retired
from tools.verification.citation_panel_fixture import _projection
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards


def _clock():
    return datetime.now(UTC)


def _fixture(original, plan, ticket, ordered, rows, draw):
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY, Storage
    else:
        from tests.unit.test_experiment_progress import POLICY, Storage

    assert POLICY.synthetic and original.synthetic
    frames = tuple(r for r in rows if r[0] in ("cell_request", "cell_response"))
    start = ordered.opened - timedelta(seconds=1)
    old = _projection(original, ordered.study, start, ORDERED).build()
    active = replace(plan.build(), execution=_digest(draw))
    cell = verify_cell(old, active, ordered, frames, POLICY)
    panel = replace(active, inherited=cell)

    class Journal(Storage):
        """The unit fake normally generates only first-generation entries."""

        epoch = 1

        def append(self, kind, pos, data, pin):
            super().append(kind, pos, data, pin)
            if kind != "response" and self.epoch != 1:
                row = self.entries[-1].model_copy(update={"generation": self.epoch})
                self.tip = row.computed_head()
                self.entries[-1] = row.model_copy(update={"head": self.tip})

    store = Journal(panel.batch, 0, panel.key, registration=panel.registration)
    store.ticket = store.ticket.model_copy(
        update=dict(ticket=ticket, opens=panel.opened)
    )
    store.now = panel.opened
    if store.now > _clock():
        wait = (store.now - _clock()).total_seconds()
        assert wait < 2
        sleep(max(0, wait))
    return panel, store, POLICY


def _reject(cmd, method, *args):
    try:
        cmd(method, *args)
    except DBAPIError as error:
        if error.orig.sqlstate not in ("P0001", "P0002"):
            raise
    else:
        raise AssertionError(f"Unexpected synthetic admission: {method}")


def _redirect(conn, cursor, statement, params, context, many):
    assert not many
    if statement.startswith("SELECT gmi.study_panel_"):
        return _local(statement), params
    assert statement.startswith("SET LOCAL ")
    return statement, params


def _race(cmd, key, item, history, deadline):
    start = Barrier(2, timeout=8)

    def competing(n):
        agent = uuid5(key[0], f"successor-{n}")
        start.wait()
        try:
            raw = cmd(
                "panel_launch_claim", *key, agent, item.cursor, history, deadline, 1
            )
        except DBAPIError as error:
            if error.orig.sqlstate != "P0002":
                raise
            return None
        return agent, Lease.model_validate_json(json.dumps(raw, allow_nan=False))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(competing, (1, 2)))
    (winner,) = (v for v in results if v is not None)
    return winner


def _corrupt(admin, ticket, cmd, pending, wake):
    """Revoke the disposable plan, then independently challenge all three books."""
    cases = (
        (
            "UPDATE panel_fixture.evaluation_plans SET withdrawn=clock_timestamp() "
            "WHERE study=(SELECT study FROM panel_fixture.evaluation_tickets "
            "WHERE ticket=%s)",
            "inactive",
        ),
        (
            "UPDATE panel_fixture.evaluation_risk_checks SET balances="
            "jsonb_set(balances,'{0,0}','0') WHERE ticket=%s",
            "reconcile",
        ),
        (
            "UPDATE panel_fixture.evaluation_risk_checks SET balances="
            "jsonb_set(balances,'{1,0}','0') WHERE ticket=%s",
            "reconcile",
        ),
        (
            "UPDATE panel_fixture.evaluation_risk_checks SET balances="
            "jsonb_set(balances,'{2,0}','1') WHERE ticket=%s",
            "reconcile",
        ),
    )
    for statement, expected in cases:
        # Both probes use other connections and committed synthetic facts.
        with admin.begin() as c:
            original = c.exec_driver_sql(
                "SELECT balances FROM panel_fixture.evaluation_risk_checks "
                "WHERE ticket=%s AND reason='admit'",
                (ticket,),
            ).scalar_one()
            assert c.exec_driver_sql(statement, (ticket,)).rowcount == 1
        assert cmd("panel_pending", *pending) == expected
        assert wake() is None
        _reject(
            cmd,
            "panel_launch_claim",
            *pending[:2],
            uuid5(ticket, "blocked"),
            _digest("cursor"),
            *pending[2:],
            0,
        )
        with admin.begin() as c:
            if expected == "inactive":
                changed = c.exec_driver_sql(
                    "UPDATE panel_fixture.evaluation_plans SET withdrawn=NULL "
                    "WHERE study=(SELECT study FROM panel_fixture.evaluation_tickets "
                    "WHERE ticket=%s)",
                    (ticket,),
                )
            else:
                changed = c.exec_driver_sql(
                    "UPDATE panel_fixture.evaluation_risk_checks "
                    "SET balances=%s::jsonb WHERE ticket=%s",
                    (json.dumps(original), ticket),
                )
            assert changed.rowcount == 1
    assert cmd("panel_pending", *pending) == "recovering"


def _readback(admin, ticket, checkpoint, *, accepted):
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        row = sql(
            """SELECT j.request_hash,t.stopped,l.fence,e.generation,e.head,
                      a.checkpoint,a.generation,
                      panel_fixture.evaluation_panel_prior(g.owner_id,g.study,g.ticket)
                          IS NOT NULL AS historical,
                      k.balances=panel_fixture.evaluation_balances(
                          g.owner_id,(k.checked AT TIME ZONE 'UTC')::date) AS same
               FROM panel_fixture.evaluation_panel_r2 g
               JOIN panel_fixture.evaluation_tickets t USING(ticket)
               JOIN panel_fixture.evaluation_panel_intents j USING(ticket)
               JOIN panel_fixture.evaluation_risk_checks k USING(ticket)
               LEFT JOIN panel_fixture.evaluation_leases l USING(ticket)
               LEFT JOIN panel_fixture.evaluation_entries e USING(ticket)
               LEFT JOIN panel_fixture.evaluation_panel_starts a USING(ticket)
               WHERE g.singleton=8 AND t.ticket=%s AND k.reason='admit'
                 AND NOT EXISTS (SELECT FROM panel_fixture.evaluation_positions
                                 WHERE ticket=t.ticket)""",
            (ticket,),
        ).one()
        assert row[0] == _digest("cursor") and row[1] is None
        assert row[2] == (2 if accepted else 1)
        assert row[3] == (1 if checkpoint else 2 if accepted else None)
        if accepted:
            assert row[4] == row[5]
        else:
            assert row[5] is None
        assert row[6] == (2 if accepted else None)
        assert row.historical and row.same
        return books._books(c)


def _recover(admin, cmd, read, queue, proof, store, panel, policy, checkpoint):
    key = store.ticket.ticket, panel.key
    ticket = key[0]
    pending = *key, queue.history, queue.deadline
    launch = *key, _digest("cursor"), *pending[2:], proof.admission_deadline
    assert cmd("panel_pending", *pending) == "absent"
    assert read() is None and read(False) is None
    _reject(cmd, "claim", *key, uuid5(ticket, "generic"))
    first = uuid5(ticket, "first")
    claim = *key, first, _digest("cursor"), *pending[2:]
    _reject(cmd, "panel_launch_claim", *claim, 0)
    assert cmd("panel_launch", *launch) is True
    _reject(cmd, "panel_launch", *launch)
    assert cmd("panel_pending", *pending) == "recovering"
    item = read()
    assert item and item.generation == 0 and item.cursor == _digest("cursor")
    assert item.proof.session == proof.session and item.occupied_until == item.recorded
    _corrupt(admin, ticket, cmd, pending, read)
    raw = cmd("panel_launch_claim", *claim, 0)
    current = Lease.model_validate_json(json.dumps(raw, allow_nan=False))
    assert current.fence == 1 and current.head == store.tip
    lease = *key, first, 1, current.permit
    _reject(cmd, "renew", *lease, store.tip, uuid5(ticket, "other"))
    item = read()
    assert item and item.generation == 1 and item.occupied_until > _clock()
    _reject(cmd, "panel_launch_claim", *key, uuid5(ticket, "busy"), *claim[3:], 1)
    step = experiment_panel.advance(panel, store.recover(), policy)
    assert isinstance(step, Checkpoint) and step.kind == "panel"

    def mark(args):
        value = cmd("checkpoint", *args, store.tip, step.kind, step.proof, step.payload)
        store.mark(step)
        assert value == store.tip

    if checkpoint:
        store.agent = first
        mark(lease)
        assert cmd("panel_status", *key, store.tip, *pending[2:]) == "absent"
    print("synthetic-recovery", "wait_sc169_first_lease", checkpoint, flush=True)
    mirror.expire(admin, ticket)
    before = _readback(admin, ticket, checkpoint, accepted=False)
    item = read()
    assert item and item.generation == 1 and item.occupied_until < _clock()
    assert cmd("panel_pending", *pending) == "recovering"
    _reject(cmd, "claim", *key, uuid5(ticket, "generic"))
    _reject(cmd, "panel_launch_claim", *key, uuid5(ticket, "stale"), *claim[3:], 0)
    store.agent, next_lease = _race(cmd, key, item, *pending[2:])
    store.epoch = next_lease.fence
    assert store.epoch == 2 and next_lease.head == store.tip
    assert next_lease.permit != current.permit and read() is None
    successor = *key, store.agent, 2, next_lease.permit
    _reject(cmd, "checkpoint", *lease, store.tip, step.kind, step.proof, step.payload)
    if not checkpoint:
        mark(successor)
    stale = *lease, store.tip, item.until, *pending[2:]
    _reject(cmd, "panel_accept", *stale)
    assert cmd("panel_pending", *pending) == "recovering"
    assert read(False) is None

    def after_commit(method, *args):
        if method != "panel_accept":
            return cmd(method, *args)
        # Deliberately discard the committed command's return value. Only
        # independently persisted acceptance can authorize continuation.
        cmd(method, *args)
        assert cmd("panel_pending", *pending) == "accepted"
        assert cmd("panel_status", *key, store.tip, *pending[2:]) == "accepted"
        active = read(False)
        assert active and active.start.checkpoint == store.tip
        assert read() is None
        _reject(cmd, method, *args)
        _reject(cmd, "panel_launch", *launch)
        after = _readback(admin, ticket, checkpoint, accepted=True)
        assert before[:8] == after[:8] and before[9:] == after[9:]
        assert before[8] != after[8]
        return True

    return after_commit, successor, replace(proof, idle_deadline=item.until)


def _finish(
    resources,
    proof,
    gateway,
    scope,
    ticket,
    history,
    plan,
    original,
    ordered,
    rows,
    new,
    unknown,
    *,
    task,
    excluded,
    ledger,
    checkpoint,
    exercise,
):
    attest_offline_cli_guards()
    admin, runtime = resources[:2]
    engine = runtime.authenticated_engine
    assert __debug__ and original.synthetic
    assert admin.url.host == engine.url.host == "127.0.0.1"
    login = engine.url.username
    panel, store, policy = _fixture(
        original, plan, ticket, ordered, rows, "independent draw"
    )
    with admin.begin() as c:
        mirror.prepare(c, login)
        mirror.seed(c, proof, scope, store)
    execute = partial(
        turn._command, engine, proof, gateway, scope, routes=mirror.ROUTES
    )
    stop = mirror.retire(admin, execute, scope, ticket, panel.key)
    decision = closure_pin(scope.seal, panel.key, unknown.decision)
    grant = execution._grant(task, scope.owner, ledger, stop, "preview-four", "d" * 40)
    with admin.begin() as c:
        old = mirror.upgrade(c, login, scope.seal, decision, grant)
    assert len(old) == 3
    with engine.connect() as a, engine.connect() as b:
        for previous in old:
            retired._reject(partial(retired._preview, a, proof, gateway, previous))
        preview = retired._preview(a, proof, gateway, grant, bodies=True)
        digest = _fingerprint(preview, bodies=True)
        check = retired._preview(b, proof, gateway, grant)
        assert _fingerprint(check, bodies=False) == digest
        with admin.begin() as c:
            next_scope, key, pin, projected = prior._enroll(
                c, original, grant, old, execution=True, recovery=True
            )
        retired._reject(lambda: retired._preview(a, proof, gateway, grant))
        pins = dict(history=pin, projection=projected.pin)
        bound = next_scope, key, ledger
        frames = roles._read(a, proof, gateway, *bound, bodies=True, **pins)
        research = tuple(r for r in frames if not r[0].startswith("cell_"))
        assert _fingerprint(research, bodies=True) == digest
        final = roles._read(b, proof, gateway, *bound, **pins)
        expected = _fingerprint(frames, bodies=True)
        assert _fingerprint(final, bodies=False) == expected
    draw = "independent-recovery"
    resumed, journal, _ = _fixture(original, projected, key, ordered, frames, draw)
    with admin.begin() as c:
        mirror.seed(c, proof, next_scope, journal)
    packet = resumed.registration
    queue = Queue(
        next_scope,
        packet.trial,
        key,
        pin,
        packet.order.rules.review_protocol,
        packet.order.approval,
        packet.order.closes,
    )
    cmd = partial(
        turn._command, engine, proof, gateway, next_scope, routes=mirror.ROUTES
    )
    reader = engine.execution_options()
    event.listen(reader, "before_cursor_execute", _redirect, retval=True)

    def read(launch=True):
        action = queue.intent if launch else queue.wake
        return action(reader, packet, next_scope.release, _clock)

    candidate = prior._inherit(
        frames, original, projected, key, ordered, excluded, execution=_digest(draw)
    )
    assert candidate.operation != new.operation
    assert candidate.operation not in unknown.identities
    assert (
        candidate.checksum not in unknown.pins and candidate.proof not in unknown.pins
    )

    def verify_again():
        with engine.connect() as connection:
            fresh = roles._read(connection, proof, gateway, *bound, **pins)
        assert _fingerprint(fresh, bodies=False) == expected
        return fresh

    try:
        if exercise is not None:
            return exercise(
                admin,
                reader,
                cmd,
                queue,
                proof,
                resumed,
                journal,
                policy,
                candidate,
                unknown,
                checkpoint,
                verified=final,
                verify_again=verify_again,
            )
        confirm, lease, restricted = _recover(
            admin, cmd, read, queue, proof, journal, resumed, policy, checkpoint
        )
        first = experiment_panel.advance(resumed, journal.recover(), policy)
        assert isinstance(first, Action) and first.kind == "skip"
        head, contact = turn._exercise(
            confirm, lease, pin, journal, restricted, resumed, policy, candidate
        )
    finally:
        event.remove(reader, "before_cursor_execute", _redirect)
    snapshot = turn._read(admin, key, candidate, unknown, slot=8)
    observed = turn._answer(journal, candidate, resumed, policy, snapshot)
    turn._settle(cmd, journal, resumed, candidate, head, contact, observed)
    settled = turn._read(admin, key, candidate, unknown, slot=8, paid=observed.actual)
    assert settled[:3] == snapshot[:3] and settled[3][:-1] == snapshot[3]
    return {
        "prior_unaccepted_claims": 1,
        "recovered_generation": 2,
        "reused_checkpoint": int(checkpoint),
        "balance_mutations_rejected": 3,
        "withdrawal_refusals": 1,
        "concurrent_claims": 2,
        "unique_acceptance_readbacks": 1,
        "preview_slots": 4,
        "synthetic_commit": 1,
        "synthetic_remaining_units": 2 * UNIT,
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
):
    """A separate branch. The original SC168 turn remains independently runnable."""
    ledger, _, _, excluded, _, _ = details
    run = partial(
        _finish,
        task=task,
        excluded=excluded,
        ledger=ledger,
        checkpoint=checkpoint,
        exercise=exercise,
    )
    start = monotonic()
    try:
        return readback.follow(
            resources, task, proof, gateway, sixth, ticket, details, run=run
        )
    except DBAPIError as exc:
        diag = getattr(exc.orig, "diag", None)
        context = getattr(diag, "context", "") or ""
        calls = re.findall(
            r"function (?:panel_fixture\.)?([a-z_]+)\([^)]*\) line (\d+)", context
        )
        code = getattr(exc.orig, "sqlstate", None)
        if not re.fullmatch("[0-9A-Z]{5}", code or ""):
            code = "unknown"
        print(
            "synthetic-recovery",
            code,
            calls[:3],
            round(monotonic() - start, 3),
            flush=True,
        )
        raise
