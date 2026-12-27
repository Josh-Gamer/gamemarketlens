"""Disposable PG18 service pickup with one lost claim and no browser polling.

Uses the Host entry, background listener, authenticated command mirror, Queue,
resume/drive, and independent statement inspection. Only synthetic research,
custody grants, pricing fixtures and in-process supplier replies are allowed.
"""

import json
from collections import Counter
from threading import Event
from types import SimpleNamespace
from uuid import uuid5

from game_market_intel.api.bff_study_host import Continuation, Host
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import compare
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services import experiment_panel
from game_market_intel.services.experiment_bridge import Approval, Bridge
from game_market_intel.services.experiment_cited_round import Round
from game_market_intel.services.experiment_control import Command, View
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_panel_runtime import PanelRuntime
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Contact, Snapshot
from game_market_intel.services.experiment_successor import Position, Successor
from tools.verification import panel_execution_turn as turn
from tools.verification.offline_isolation import attest_offline_cli_guards
from tools.verification.panel_recovery_probe import _clock


def _receipts(rows):
    # SQL does not guarantee row order. Preserve repeated addresses, every
    # nested array's order, and exact receipt bytes (including absent bytes).
    return Counter(
        (
            tag,
            lane,
            index,
            json.dumps(fields, sort_keys=True, ensure_ascii=False, allow_nan=False),
            raw,
        )
        for tag, lane, index, fields, raw in rows
    )


def verify_receipts(fresh, verified):
    """In addition to the probe's digest, compare complete receipt multisets."""
    if not verified or _receipts(fresh) != _receipts(verified):
        raise AssertionError("Changed historical receipt set.")
    return fresh != verified


def _load(admin, panel, store):
    """Read committed fixture rows on an independent connection."""
    batch, ticket = panel.batch, store.ticket
    key = (ticket.ticket,)
    with admin.begin() as connection:
        sql = connection.exec_driver_sql
        sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        pointers = tuple(
            Ticket.model_validate(dict(row))
            for row in sql(
                "SELECT ticket,lane,binding,opens,deadline,stopped "
                "FROM panel_fixture.evaluation_tickets "
                "WHERE study=%s AND lane IN (1,2) ORDER BY lane",
                (batch.rules.study,),
            ).mappings()
        )
        assert pointers == markers(panel.registration)
        assert tuple(t.binding for t in pointers) == panel.heads
        rows = sql(
            "SELECT * FROM panel_fixture.evaluation_entries "
            "WHERE ticket=%s ORDER BY seq",
            key,
        )
        entries = tuple(Entry.model_validate(dict(r)) for r in rows.mappings())
        head = entries[-1].head if entries else ticket.binding
        records = []
        for r in sql(
            "SELECT v.operation,v.sample,v.slot,v.pin,v.request,h.issued,h.dispatched,"
            "encode(sha256(convert_to(h.response_id,'UTF8')),'hex') AS response,"
            "r.state,r.consumed,r.evidence,r.bill "
            "FROM panel_fixture.evaluation_positions v "
            "LEFT JOIN panel_fixture.evaluation_holds h USING(operation) "
            "LEFT JOIN panel_fixture.evaluation_results r USING(operation) "
            "WHERE v.ticket=%s ORDER BY v.position",
            key,
        ).mappings():
            postings = tuple(
                Posting(
                    reason=p.reason,
                    account_day=p.account_day,
                    held_change=p.held_change,
                    spent_change=p.spent_change,
                    prior=turn._balances(p.prior),
                    balances=turn._balances(p.balances),
                )
                for p in sql(
                    "SELECT * FROM panel_fixture.evaluation_postings "
                    "WHERE operation=%s ORDER BY reason",
                    (r["operation"],),
                )
            )
            records.append(
                Record(
                    study=batch.rules.study,
                    owner=batch.owner,
                    approval=batch.approval,
                    postings=postings,
                    **dict(r),
                )
            )
        checks = tuple(
            Check.model_validate(dict(r) | {"balances": turn._balances(r["balances"])})
            for r in sql(
                "SELECT * FROM panel_fixture.evaluation_risk_checks WHERE ticket=%s "
                "ORDER BY checked",
                key,
            ).mappings()
        )
        events = tuple(
            Contact.model_validate(dict(r))
            for r in sql(
                "SELECT operation,ordinal,contact,worker,generation,head,"
                "issued,checked,received,"
                "status,fingerprint FROM panel_fixture.evaluation_contacts c "
                "JOIN panel_fixture.evaluation_positions v USING(operation) "
                "WHERE v.ticket=%s ORDER BY v.position",
                key,
            ).mappings()
        )
    store.entries[:], store.rows[:], store.tip = entries, records, head
    # The active ticket cannot stand in for either closed research pointer.
    prior = tuple(Slice(t, (), (), t.binding, ()) for t in pointers)
    return Snapshot(
        (*prior, Slice(ticket, entries, tuple(records), head, checks)), events, {}
    )


def _forbid(*args):
    raise AssertionError("No external transport in the disposable probe.")


def exercise(
    admin,
    reader,
    cmd,
    queue,
    proof,
    panel,
    store,
    policy,
    candidate,
    unknown,
    checkpoint,
    *,
    verified,
    verify_again,
):
    """Kill the first claimant before it writes. The sole listener must recover."""
    attest_offline_cli_guards()
    assert __debug__ and not checkpoint and panel.synthetic and policy.synthetic
    assert admin.url.host == reader.url.host == "127.0.0.1"
    packet, scope = panel.registration, queue.scope
    assert packet.continuation and queue.ticket == store.ticket.ticket
    grant = SimpleNamespace(
        ticket=queue.ticket,
        seal=packet.seal,
        projection=panel.key,
        deadline=queue.deadline,
        version="independent-panel-v6b",
        allocated=True,
        inline=False,
        preview=None,
        release=scope.release,
    )
    approval = Approval(
        scope,
        queue.trial,
        packet.scope,
        packet.budget.key,
        packet.budget.daily.receipt if packet.budget.daily else None,
        packet.order.rules,
        panel.reviewers,
    )
    disconnected, done = Event(), Event()
    commands, settled, failures, results = [], [], [], []
    reordered = 0

    def verify(registration):
        nonlocal reordered
        assert registration == packet
        reordered += int(verify_receipts(verify_again(), verified))

    report = SimpleNamespace(receipt=panel.heads[0])
    review = SimpleNamespace(
        bind=verify,
        order=SimpleNamespace(
            lanes=(SimpleNamespace(retained=SimpleNamespace(report=report)),)
        ),
    )

    class Mirror(Bridge):
        def current(self):
            self.authorize()
            self.permit()
            self.approval.match(packet, self.release())
            assert packet.order.opens <= self.clock() < queue.deadline

        def snapshot(self):
            self.current()
            return _load(admin, panel, store)

        def apply(self, method, *args, **checks):
            self.current()
            for limit in checks.values():
                if limit is not None:
                    assert self.clock() < limit
            commands.append(method)
            result = cmd(method, *args)
            if method == "panel_launch_claim":
                assert disconnected.is_set()
                assert result["fence"] == commands.count(method)
                if result["fence"] == 1:
                    raise ConnectionError("Synthetic lost claim reply.")
            return result

    class Vote(Round):
        def confirm(self, bridge, snapshot, changed, sealed):
            assert not sealed and not snapshot.slices[-1].entries
            assert bridge.snapshot().slices[-1].head == changed
            verify(packet)
            return store.recover()

        def execute(self, bridge, gate, snapshot, worker, client):
            assert disconnected.is_set() and worker and client is _forbid
            assert self.phase(snapshot) == "advance"
            gate.review(bridge, self.step)
            p = self.step.proposal
            assert p.position <= 5
            args = worker.args(self.journal.head)
            if self.step.kind in ("skip", "prepare"):
                head = cmd(
                    "prepare",
                    *args,
                    p.operation,
                    p.sample,
                    p.position,
                    p.slot,
                    p.proof,
                    p.checksum,
                    p.content,
                )
                assert head != self.journal.head
                return "recorded", worker
            assert self.step.kind == "reserved"
            contact = uuid5(p.operation, "contact")
            head = cmd("contact", *args, p.operation, 0, contact)
            confirmed = cmd("confirm", *worker.args(head), p.operation, 0, contact)
            assert (
                confirmed["request"] == p.checksum and confirmed["response_id"] is None
            )
            assert confirmed["operation"] == str(p.operation) and confirmed[
                "contact"
            ] == str(contact)
            assert bridge.snapshot().slices[-1].head == head
            assert store.rows.pop().operation == p.operation
            before = turn._read(admin, queue.ticket, p, unknown, slot=8)
            reply = turn._answer(store, p, panel, policy, before)
            turn._settle(cmd, store, panel, p, head, contact, reply)
            after = turn._read(
                admin, queue.ticket, p, unknown, slot=8, paid=reply.actual
            )
            assert after[:3] == before[:3] and after[3][:-1] == before[3]
            settled.append(p.operation)
            return "answered", worker

    class Lane(Successor):
        def position(self):
            now = _clock()
            assert disconnected.wait(5)
            verify(packet)
            snap = self.study.bridge.snapshot()
            journal = store.recover()
            step = experiment_panel.advance(panel, journal, policy)
            if journal.position == 3:
                step = compare(journal, candidate, policy)
            vote = Vote(panel, journal, step)

            def inspect(b, next_step):
                verify(packet)
                assert step == next_step and b.snapshot() == snap
                assert now <= _clock() < now + REFERENCE_TTL

            gate = SimpleNamespace(
                grant=grant,
                panel=panel,
                snapshot=snap,
                observed_at=now,
                until=now + REFERENCE_TTL,
                review=inspect,
            )
            # Deliberately withhold further synthetic work after two receipts.
            return Position(
                snap,
                None,
                journal,
                vote=vote,
                panel_gate=gate if len(settled) < 2 else None,
            )

    class Listener(PanelRuntime):
        def _listen(self, engine, bind, client, revalidate, failure):
            try:
                super()._listen(engine, bind, client, revalidate, failures.append)
            finally:
                done.set()

        def _run(self, *args, **kwargs):
            outcome = super()._run(*args, **kwargs)
            results.append(outcome)
            return outcome

    class Service(Host):
        def bind(self, owner, session, authorize, cancelled):
            assert (owner, session) == (proof.owner, proof.session)

            def permit():
                assert not cancelled()

            bridge = Mirror(
                _forbid,
                packet,
                approval,
                calibrated_cost_policy(),
                lambda: scope.release,
                authorize,
                _clock,
                permit,
            )
            return Study(
                bridge,
                SimpleNamespace(synthetic=False, registration=packet.seal),
                None,
                packet.scope,
                grant,
            )

    runtime = Listener(grant, packet, queue, _clock, durable_launch=True)
    host = Service(
        SimpleNamespace(repair=None),
        packet.trial,
        _forbid,
        _clock,
        None,
        _forbid,
        Continuation(verify, lambda study: Lane(study, None, None, review)),
        _forbid,
        runtime,
    )
    try:

        def authorize():
            assert not disconnected.is_set()

        host.activate(reader)
        with authorization_scope(proof):
            args = proof.owner, proof.session, authorize, disconnected.is_set
            lane = host._panel_lane(*args)
            view = View.initial_panel(lane, lane.study.bridge.snapshot())
            command = Command(
                experiment="controlled-pair-v1",
                registration=packet.seal,
                action="advance",
                ticket=queue.ticket,
                expected=view.cursor,
            )
            response = host.handle(command, *args)
            disconnected.set()
        assert response["status"] == "recovering" and done.wait(180)
    finally:
        host.close()
    if failures and (len(failures) > 1 or not isinstance(failures[0], ConnectionError)):
        raise failures[-1]
    assert len(failures) == 1 and len(results) == 1
    assert results[0].status == "blocked" and results[0].finding.stage == "answered"
    assert commands.count("panel_launch") == commands.count("panel_accept") == 1
    assert (
        commands.count("panel_launch_claim") == 2 and commands.count("checkpoint") == 1
    )
    last = _load(admin, panel, store)
    assert len(last.events) == len(set(settled)) == len(settled) == 2
    assert [r.state for r in store.rows] == ["skipped"] * 3 + ["answered"] * 2
    assert store.entries[0].generation == 2 and len(store.recover().steps) == 5
    return {
        "host_commands": 1,
        "closed_research_markers": sum(
            s.ticket.stopped is not None for s in last.slices[:2]
        ),
        "reordered_reads": reordered,
        "browser_polls": 0,
        "prior_unaccepted_claims": 1,
        "recovered_generation": 2,
        "unique_acceptance_readbacks": 1,
        "synthetic_commit": 2,
        "synthetic_duplicates_rejected": 2,
    }
