"""Service lifecycle tests using synthetic custody, an in-memory queue and no HTTP."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_study_host import Continuation, Host
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_panel_queue, experiment_panel_worker
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_panel_projection import Lane
from game_market_intel.services.experiment_panel_recovery import Finding
from game_market_intel.services.experiment_panel_runtime import (
    PanelGrant,
    PanelRuntime,
    PreviewReceipt,
)
from game_market_intel.services.experiment_panel_worker import Result
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_successor import Successor

if TYPE_CHECKING:
    from test_experiment_panel_queue import BOUND, HEAD, NOW, _closing_frames, _Panel
    from test_experiment_panel_queue import job as queue_fixture
else:
    from tests.unit.test_experiment_panel_queue import (
        BOUND,
        HEAD,
        NOW,
        _closing_frames,
        _Panel,
    )
    from tests.unit.test_experiment_panel_queue import job as queue_fixture

job = queue_fixture
VERSIONS = {
    PROTOCOL: "independent-panel-v2",
    COMBINED: "independent-panel-v3",
    ORDERED: "independent-panel-v4",
    CITATION: "independent-panel-v5",
    CHOICE: "independent-panel-v6",
}


def _grant(job: _Panel) -> PanelGrant:
    q = job.queue
    end = job.packet.order.closes + timedelta(seconds=1)

    def lane(index: int) -> Lane:
        return Lane(
            head=str(index + 1) * 64,
            case=str(index + 3) * 64,
            signature=str(index + 5) * 64,
            closed=job.packet.order.opens - timedelta(seconds=1),
            authority=job.packet.order.selections[index].evidence_rights,
            retain_until=end,
            revoked=False,
            evidence=(
                EvidenceUse(
                    key="source",
                    record=str(1 + index) * 64,
                    license_sha256=str(3 + index) * 64,
                    control=frozenset({"review", "display", "export", "retain"}),
                    candidate=frozenset({"review", "display", "export", "retain"}),
                    valid_until=end,
                    revoked=False,
                ),
            ),
        )

    def previous(index: int) -> Lane:
        current = lane(index)
        receipt = current.evidence[0].model_copy(
            update={"license_sha256": str(index + 7) * 64}
        )
        return current.model_copy(
            update={"authority": "a" * 64, "evidence": (receipt,)}
        )

    grant = PanelGrant(
        version=(
            "independent-panel-v6"
            if q.protocol == CHOICE
            else "independent-panel-v5"
            if q.protocol == CITATION
            else "independent-panel-v4"
            if q.protocol == ORDERED
            else "independent-panel-v3"
            if q.protocol == COMBINED
            else "independent-panel-v2"
        ),
        owner=q.scope.owner,
        study=q.scope.study,
        trial=q.trial,
        ticket=q.ticket,
        seal=q.scope.seal,
        release=q.scope.release,
        protocol=q.protocol,
        approval=q.approval,
        history=q.history,
        ledger="d" * 64,
        projection="e" * 64,
        deadline=q.deadline,
        lanes=(lane(0), lane(1)),
        predecessor=(previous(0), previous(1))
        if q.protocol in (CITATION, CHOICE)
        else None,
    )
    if q.protocol != CHOICE:
        return grant
    return _with_receipt(grant)


def _with_receipt(grant: PanelGrant) -> PanelGrant:
    preview = digest("separate preview registration")
    event = digest("synthetic independent receipt")
    scope = grant.preview_scope()
    receipt = PreviewReceipt(
        preview_seal=preview,
        event_digest=event,
        scope=scope,
        binding=digest(
            [
                "panel-replacement-v1",
                scope,
                preview,
                event,
                grant.seal,
                str(grant.ticket),
                grant.history,
                grant.projection,
            ]
        ),
    )
    return grant.model_copy(update={"receipt": receipt})


def _registration(job: _Panel) -> Mock:
    """Stand in for historical custody only. Use the actual order and queue pins."""
    return Mock(
        seal=job.packet.seal,
        trial=job.packet.trial,
        deployment=job.release,
        order=job.packet.order,
        budget=job.packet.budget,
        frozen=True,
        second_execution=(),
        continuation=Mock(ticket=uuid4(), origin=uuid4(), execution_positions=()),
    )


def test_choice_requires_its_own_preflight_before_activation() -> None:
    job = _Panel(linked=CHOICE)
    packet = _registration(job)
    live = _grant(job)
    receipt = live.receipt
    assert receipt
    prior = live.model_copy(
        update=dict(
            preview=True, receipt=None, seal=receipt.preview_seal, ticket=uuid4()
        )
    )
    assert prior.preview_scope() == receipt.scope
    preview_packet = _registration(job)
    preview_packet.seal = prior.seal
    queue = prior.queue(preview_packet, job.release)
    service = PanelRuntime(prior, preview_packet, queue, job.clock)
    pool = Mock()
    with pytest.raises(PermissionError, match="sizing-only"):
        service.activate(pool, Mock(), Mock(), Mock(), None, Mock(), Mock(), Mock())
    pool.submit.assert_not_called()
    for grant in (prior, live):
        assert grant.accepts_profile(choice=True, replacement=False)
        assert not grant.accepts_profile(choice=True, replacement=True)
        assert not grant.accepts_profile(replacement=False)
        assert not grant.accepts_profile(replacement=True)
    retired = prior.model_copy(
        update=dict(version="independent-panel-v5", protocol=CITATION)
    )
    assert retired.accepts_profile(replacement=True)
    assert not retired.accepts_profile(choice=True, replacement=False)
    assert retired.preview_scope() != receipt.scope
    for change in (
        dict(receipt=None),
        dict(preview=True),
        dict(predecessor=None),
        dict(ledger=digest("another ledger")),
        dict(history=digest("another study history")),
        dict(ticket=uuid4()),
        dict(receipt=receipt.model_copy(update=dict(scope=retired.preview_scope()))),
        dict(receipt=receipt.model_copy(update=dict(event_digest=digest("other")))),
    ):
        altered = live.model_copy(update=change)
        assert not altered.accepts_profile(choice=True, replacement=False)
        with pytest.raises(PermissionError):
            altered.queue(packet, job.release)


def test_replacement_binds_preflight_and_receipt_to_the_execution_draw() -> None:
    job = _Panel(linked=CHOICE)
    packet = _registration(job)
    old = _grant(job)
    wire = old.model_dump_json()
    assert '"execution"' not in wire and old.receipt
    assert old.accepts_profile(replacement=False, choice=True)
    assert not old.accepts_profile(replacement=False, execution=True)

    # Keep the research and method constant to isolate the draw's effect.
    draw = digest("synthetic replacement draw")
    raw = old.model_copy(
        update=dict(version="independent-panel-v6b", execution=draw, receipt=None)
    )
    live = PanelGrant.model_validate_json(_with_receipt(raw).model_dump_json())
    receipt = live.receipt
    assert receipt and receipt.scope == live.preview_scope() != old.preview_scope()
    assert live.protocol == old.protocol == CHOICE
    assert live.execution == draw and draw not in repr(live)
    assert live.queue(packet, job.release) == job.queue
    prior = raw.model_copy(
        update=dict(preview=True, seal=receipt.preview_seal, ticket=uuid4())
    )
    assert prior.preview_scope() == receipt.scope
    preview_packet = _registration(job)
    preview_packet.seal = prior.seal
    queue = prior.queue(preview_packet, job.release)
    service = PanelRuntime(prior, preview_packet, queue, job.clock)
    pool = Mock()
    with pytest.raises(PermissionError, match="sizing-only"):
        service.activate(pool, Mock(), Mock(), Mock(), None, Mock(), Mock(), Mock())
    pool.submit.assert_not_called()

    for grant in (prior, live):
        assert grant.accepts_profile(replacement=False, execution=True)
        assert not grant.accepts_profile(replacement=False, choice=True)
        assert not grant.accepts_profile(replacement=False)
        assert not grant.accepts_profile(replacement=True)
        assert not grant.accepts_profile(replacement=True, execution=True)
        assert not grant.accepts_profile(replacement=False, choice=True, execution=True)
    other = raw.model_copy(update=dict(execution=digest("different draw")))
    assert other.preview_scope() != receipt.scope
    for change in (
        dict(receipt=None),
        dict(receipt=old.receipt),
        dict(receipt=_with_receipt(other).receipt),
        dict(receipt=receipt.model_copy(update=dict(binding=old.receipt.binding))),
        dict(execution=None),
        dict(execution=other.execution),
        dict(version=old.version),
        dict(protocol=CITATION),
        dict(predecessor=None),
        dict(history=digest("foreign history")),
        dict(ticket=uuid4()),
    ):
        altered = live.model_copy(update=change)
        assert not altered.accepts_profile(replacement=False, execution=True)
        with pytest.raises(PermissionError):
            altered.queue(packet, job.release)
    impostor = old.model_copy(update=dict(receipt=receipt))
    assert not impostor.accepts_profile(replacement=False, choice=True)
    with pytest.raises(PermissionError):
        impostor.queue(packet, job.release)
    assert old.model_dump_json() == wire and old.queue(packet, job.release) == job.queue


def test_replacement_rejects_reused_draw_even_with_recomputed_receipt() -> None:
    job = _Panel(linked=CHOICE)
    packet = _registration(job)
    old = _grant(job)
    for pin in (
        "0" * 64,
        old.seal,
        old.protocol,
        old.approval,
        old.history,
        old.projection,
        old.ledger,
    ):
        preview = old.model_copy(
            update=dict(
                version="independent-panel-v6b",
                execution=pin,
                preview=True,
                receipt=None,
            )
        )
        live = _with_receipt(preview.model_copy(update=dict(preview=None)))
        for grant in (preview, live):
            assert not grant.accepts_profile(replacement=False, execution=True)
            with pytest.raises(PermissionError):
                grant.queue(packet, job.release)


def test_canonical_grant_rejects_misbindings(job: _Panel) -> None:
    original = _grant(job)
    wire = original.model_dump_json()
    assert '"control":["display","export","retain","review"]' in wire
    grant = PanelGrant.model_validate_json(wire)
    assert grant == original and grant.model_dump_json() == wire
    assert grant.protocol == job.packet.order.rules.review_protocol
    assert grant.version == VERSIONS[grant.protocol]
    packet = _registration(job)
    assert grant.queue(packet, job.release) == job.queue
    if grant.predecessor:
        first, second = grant.predecessor
        withdrawn = first.evidence[0].model_copy(update={"revoked": True})
        switched = first.evidence[0].model_copy(
            update={"license_sha256": grant.lanes[1].evidence[0].license_sha256}
        )
        for wrong in (
            None,
            grant.lanes,
            (first.model_copy(update={"evidence": (switched,)}), second),
            (second, first),
            (first.model_copy(update={"revoked": True}), second),
            (first.model_copy(update={"evidence": (withdrawn,)}), second),
        ):
            with pytest.raises((ValueError, PermissionError)):
                grant.model_copy(update={"predecessor": wrong}).queue(
                    packet, job.release
                )
    for other, version in VERSIONS.items():
        if other == grant.protocol:
            continue
        for mismatch in (
            dict(version=version),
            dict(protocol=other),
            dict(version=version, protocol=other),
        ):
            with pytest.raises(PermissionError):
                grant.model_copy(update=mismatch).queue(packet, job.release)
    for patch in (
        dict(release="f" * 40),
        dict(protocol="0" * 64),
        dict(history=grant.projection),
        dict(deadline=packet.order.opens),
        dict(owner=uuid4()),
        dict(study=uuid4()),
        dict(ticket=packet.continuation.ticket),
        dict(
            lanes=(grant.lanes[0].model_copy(update={"revoked": True}), grant.lanes[1])
        ),
    ):
        with pytest.raises((ValueError, PermissionError)):
            grant.model_copy(update=patch).queue(packet, job.release)


@pytest.mark.parametrize("field", ["history_pin", "protocol_hash"])
def test_other_accepted_panel_cannot_resume(job: _Panel, field: str) -> None:
    grant = _grant(job)
    queue = grant.queue(_registration(job), job.release)
    job.value = "accepted"
    foreign = {"9" * 64} if field == "history_pin" else set(VERSIONS) - {queue.protocol}
    client = Mock()
    for attempt, value in enumerate(sorted(foreign), 1):
        job.row[field] = value
        with pytest.raises(PermissionError, match="Unverified panel session"):
            queue.run(job.engine, job.lane(), client, previous=job.worker)
        assert job.scalar.call_count == attempt
        assert not job.sessions and current_authorization() is None
        client.assert_not_called()


@pytest.mark.parametrize("drift", [False, True])
def test_one_pickup_drives_two_ballots_without_a_browser(
    monkeypatch: pytest.MonkeyPatch, job: _Panel, drift: bool
) -> None:
    """Exercise real wake, resume and drive with synthetic SQL and ballot receipts."""
    grant = _grant(job)
    queue = grant.queue(_registration(job), job.release)
    job.value = "accepted"
    client = Mock()
    writes: list[str] = []
    prior = tuple(Mock(ticket=Mock(lane=i, stopped=NOW)) for i in (1, 2))
    mark = Mock(kind="panel", head=HEAD, evidence=BOUND, recorded=NOW)
    entries = [mark]
    operations = (uuid4(), uuid4())
    steps: list[Mock] = []

    def advance(*args: object) -> tuple[str, Worker]:
        held = args[3]
        assert isinstance(held, Worker) and held.agent == job.worker.agent
        assert current_authorization() == job.proof
        sent = len(writes) % 2 == 1
        if sent:
            steps[-1] = Mock(state="done", ledger=steps[-1].ledger)
        else:
            ledger = Mock(operation=operations[len(steps)])
            steps.append(Mock(state="reserved", ledger=ledger))
        steps[-1].prepared.recorded = NOW
        writes.append("answered" if sent else "recorded")
        entries.append(Mock(head=str(len(writes)) * 64, prior=entries[-1].head))
        if drift and len(writes) == 2:
            job.row["history_pin"] = "9" * 64
        return writes[-1], held

    def read() -> Mock:
        lane = Mock(
            head=entries[-1].head,
            ticket=job.worker.ticket,
            entries=tuple(entries),
            records=tuple(step.ledger for step in steps),
        )
        journal = Mock(
            ticket=lane.ticket,
            head=lane.head,
            checkpoints=(mark,),
            position=len(steps),
            steps=tuple(steps),
        )
        vote = Mock(journal=journal, execute=advance)
        vote.phase.return_value = "advance"
        return Mock(
            snapshot=Mock(slices=(*prior, lane), events=()),
            journal=journal,
            vote=vote,
            voting_gate=None if len(writes) == 4 else Mock(),
        )

    # The independent financial reducer is covered by the service replay tests.
    hold = job.packet.budget.items[23]
    recorded = Finding("reserved", False, hold, None, "reservation")
    answered = Finding("answered", False, 0, 15000, "none")
    inspected = Mock(side_effect=[recorded, answered] * 2)
    monkeypatch.setattr(experiment_panel_worker, "inspect", inspected)
    monkeypatch.setattr(Successor, "position", Mock(side_effect=read))
    outcome = queue.run(job.engine, job.lane(), client, previous=job.worker)
    assert outcome == (Result("reconcile") if drift else Result("blocked", answered))
    assert writes == ["recorded", "answered"] * (1 if drift else 2)
    assert [c.args[2] for c in inspected.call_args_list] == [
        op for op in operations[: len(steps)] for _ in range(2)
    ]
    assert len(job.sessions) == 1
    assert "study_panel_status(" in str(job.sessions[0].execute.call_args.args[0])
    assert current_authorization() is None
    client.assert_not_called()


def _host(job: _Panel, mp: pytest.MonkeyPatch) -> tuple[Host, PanelRuntime]:
    grant = PanelGrant.model_validate_json(_grant(job).model_dump_json())
    queue = grant.queue(_registration(job), job.release)
    panel = PanelRuntime(grant, job.packet, queue, job.clock)
    old = job.lane()

    def bind(
        owner: UUID, session: UUID, authorize: object, cancelled: object
    ) -> object:
        assert (owner, session) == (job.proof.owner, job.proof.session)
        assert callable(authorize) and callable(cancelled)
        authorize()
        assert not cancelled()
        bridge = replace(job.bridge, authorize=authorize)
        return replace(old.study, bridge=bridge, panel=grant)

    mp.setattr(Host, "bind", Mock(side_effect=bind))
    host = Host(
        Mock(repair=None),
        grant.trial,
        job.unit,
        job.clock,
        Mock(),
        Mock(),
        Continuation(Mock(), lambda study: replace(old, study=study)),
        Mock(),
        panel,
    )
    return host, panel


def test_two_closed_pointers_offer_only_the_panel() -> None:
    parts = (Mock(), Mock(head=HEAD, ticket=_Panel().worker.ticket))
    state = Mock(
        snapshot=Mock(slices=parts, events=()),
        journal=None,
        trace=None,
        second=Mock(),
        prior=Mock(head=HEAD, decision=BOUND, report=Mock(receipt="x")),
    )
    assert View.following(state, HEAD).lane == 0
    state.second = None
    assert View.following(state, HEAD).lane == 2


@pytest.mark.parametrize(
    "prior", ["empty", "absent", "accepted", "reconcile", "inactive"]
)
def test_http_can_only_admit_the_initial_checkpoint(prior: str, job: _Panel) -> None:
    grant = _grant(job)
    lane = Mock()
    lane.study.panel = grant
    lane.study.bridge.registration = job.packet
    ticket = job.worker.ticket
    journal = Mock(
        ticket=ticket,
        head=BOUND if prior == "empty" else HEAD,
        position=0,
        checkpoints=() if prior == "empty" else (Mock(head=HEAD, kind="panel"),),
    )
    state = Mock(
        snapshot=Mock(events=()),
        prior=Mock(head=HEAD, decision=BOUND, report=Mock(receipt="r")),
        trace=None,
        journal=journal,
    )
    state.vote.phase.return_value = "advance"
    state.vote.step = Checkpoint("panel", BOUND, BOUND, b"synthetic")
    held = Mock()
    lane.study.bridge.claim.return_value = held
    state.vote.execute.return_value = ("recorded", held)
    lane.position.return_value = state
    panel = Mock(packet=job.packet, grant=grant)
    panel.queue.status.return_value = prior
    view = View.following(state, job.packet.seal)
    action = Command(
        experiment="controlled-pair-v1",
        registration=job.packet.seal,
        action="advance",
        ticket=ticket.ticket,
        expected=view.cursor,
    )
    control = Control()

    def submit() -> object:
        return control.follow(
            lane, action, Mock(), Mock(), panel=panel, review_client=Mock()
        )

    if prior in ("empty", "absent"):
        assert submit() == "accepted"
        panel.admit.assert_called_once_with(held, held.read.return_value)
    else:
        with pytest.raises(PermissionError):
            submit()
        panel.admit.assert_not_called()
    assert state.vote.execute.call_count == int(prior == "empty")
    assert lane.study.bridge.claim.call_count == int(prior == "absent")


@pytest.mark.parametrize("broken_sink", [False, True])
@pytest.mark.parametrize("timeout", [False, True])
def test_background_turn_has_its_own_receipts(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    broken_sink: bool,
    timeout: bool,
) -> None:
    import json
    import logging

    from game_market_intel.api import bff_study_host, request_diagnostics
    from game_market_intel.api.bff_research_observation import BffResearchObservation
    from game_market_intel.services import experiment_panel_wire as wire
    from game_market_intel.services.experiment_timing import (
        SAMPLES_PER_RECEIPT,
        monitor,
        request_reference,
    )
    from game_market_intel.services.experiment_transmission import _ContactTiming

    job = _Panel()
    host, runtime = _host(job, monkeypatch)
    job.value = "accepted"
    job.now = job.worker.lease.until
    job.scalar.side_effect = [TimeoutError("synthetic-private"), job.row, job.row]
    delays = _elapsed(job, runtime, monkeypatch)
    lines: list[str] = []
    finished = Event()
    caplog.set_level(logging.INFO, logger=wire.__name__)

    def sink(line: str) -> None:
        lines.append(line)
        if broken_sink:
            raise RuntimeError("synthetic-private")

    monkeypatch.setattr(
        bff_study_host, "BffResearchObservation", lambda: BffResearchObservation(sink)
    )

    def resume(*args: object, **kwargs: object) -> Result:
        assert not request_diagnostics.request_reference()
        timer = _ContactTiming(24)
        error = wire.WireDeadline("synthetic-private") if timeout else None
        try:
            with timer.turn(), timer.measure("model_turn"):
                for ms in range(SAMPLES_PER_RECEIPT):
                    timer.record("model_sql", ms, "ok")
                with timer.step("model_wire"):
                    wire._Progress(received=121 if timeout else 1).report(0, 120, error)
                    if error:
                        raise error
                with timer.step("model_settle_readback"):
                    pass
        except wire.WireDeadline as exc:
            timer.stop(0, exc)
            return Result("reconcile", Finding("checked", False, 1, None, "none"))
        else:
            return Result("complete")
        finally:
            finished.set()

    run = Mock(side_effect=resume)
    monkeypatch.setattr(experiment_panel_queue, "resume", run)
    caller, outer = str(uuid4()), Mock()
    trace = request_diagnostics.RequestTrace(caller, "study", 0, outer)
    token = request_diagnostics._current.set(trace)
    try:
        with monitor(outer, request_id=caller):
            host.activate(job.engine)
            assert finished.wait(5)
            assert request_reference() == caller
    finally:
        request_diagnostics._current.reset(token)
        host.close()
    run.assert_called_once()
    outer.assert_not_called()
    assert delays == [2] and runtime._attention.is_set() == timeout
    rows = [json.loads(line) for line in lines]
    ref = rows[0]["request_id"]
    assert UUID(ref).version == 4 and all(row["request_id"] == ref for row in rows)
    assert [row["event"] for row in rows] == [
        "study_failure",
        "study_turn_ms",
        "study_turn_ms",
        "study_request",
    ]
    assert rows[3]["action"] == "worker"
    assert rows[3]["phase_calls"]["worker"] == 1
    assert rows[0]["reason"] == "timeout"
    assert rows[1]["samples"] == [
        [24, "model_sql", ms, "ok"] for ms in range(SAMPLES_PER_RECEIPT)
    ]
    middle = [] if timeout else ["model_settle_readback"]
    outcome = "timeout" if timeout else "ok"
    assert [(s, p, r) for s, p, _, r in rows[2]["samples"]] == [
        (24, phase, outcome) for phase in ("model_wire", *middle, "model_turn")
    ]
    calls = [m for m in caplog.messages if m.startswith("study_blind_wire ")]
    stops = [m for m in caplog.messages if m.startswith("study_model_stop ")]
    assert len(calls) == 1 and len(stops) == int(timeout)
    assert all(f"request_id={ref}" in message for message in (*calls, *stops))
    emitted = "".join(lines) + caplog.text
    assert caller not in emitted and "synthetic-private" not in emitted
    for key in ("session_id", "owner", "credential_digest", "ticket", "study"):
        assert job.row[key] not in emitted


@pytest.mark.parametrize("restart,lost", [(False, False), (False, True), (True, False)])
def test_host_pickup_uses_only_durable_start(
    monkeypatch: pytest.MonkeyPatch, restart: bool, lost: bool, job: _Panel
) -> None:
    host, runtime = _host(job, monkeypatch)
    picked = Event()
    job.scalar.return_value = job.row if restart else None
    job.value = "accepted" if restart else "absent"
    if restart:
        job.now = job.worker.lease.until
        job.row["auth"] = "verification_required"

    def refresh(owner: UUID) -> None:
        assert checking_session() is not None and owner == job.proof.owner
        job.row["auth"] = "authorized"

    def commit() -> None:
        if job.value == "absent":
            job.value = True
        elif job.value is True:
            job.value = "accepted"
            job.scalar.return_value = job.row
            if lost:
                raise ConnectionError

    job.committed.side_effect = commit

    def resume(*args: object, **kwargs: object) -> Result:
        current = current_authorization()
        assert current is not None and current == job.proof
        assert current.admission_deadline == job.until
        lane = args[0]
        assert isinstance(lane, Successor)
        lane.study.bridge.authorize()
        assert lane.study.bridge is not job.bridge
        prior = kwargs["previous"]
        if restart:
            assert prior is None
        else:
            assert prior == replace(job.worker, bridge=lane.study.bridge)
        picked.set()
        return Result("reconcile")

    run = Mock(side_effect=resume)
    monkeypatch.setattr(experiment_panel_queue, "resume", run)
    checkpoint = Mock(kind="panel", evidence=BOUND, head=HEAD)
    journal = Mock(
        ticket=job.worker.ticket,
        position=0,
        steps=(),
        head=HEAD,
        checkpoints=(checkpoint,),
    )
    try:
        with authorization_scope(job.proof):
            host.activate(job.engine, refresh)
            if not restart:
                if lost:
                    with pytest.raises(ConnectionError):
                        runtime.admit(job.worker, journal)
                else:
                    runtime.admit(job.worker, journal)
        assert picked.wait(5)
        with authorization_scope(job.proof), pytest.raises(PermissionError):
            runtime.admit(job.worker, journal)
    finally:
        host.close()
    run.assert_called_once()
    writes = [
        s
        for s in job.sessions
        if "study_panel_accept(" in str(s.execute.call_args.args[0])
    ]
    assert len(writes) == int(not restart)


def test_only_an_authenticated_empty_packet_signals_waiting_for_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _Panel(linked=CHOICE)
    host, runtime = _host(job, monkeypatch)
    packet = _registration(job)
    packet.scope = job.packet.scope
    runtime.packet = packet
    bridge = MagicMock(approval=job.bridge.approval, registration=packet)
    monkeypatch.setattr(Host, "bind", Mock(return_value=Mock(bridge=bridge)))
    tx = bridge.factory.return_value.__enter__.return_value
    command = Command(
        experiment="controlled-pair-v1", registration=packet.seal, action="read"
    )
    authorize = Mock()
    info = dict(
        scope=packet.scope, seal=packet.seal, tickets=0, positions=0, contacts=0
    )

    def read(**changes: object) -> dict[str, object]:
        tx.evaluation.receipts.return_value = (
            ("packet", -1, 0, info | changes, packet.seal),
        )
        return host.handle(
            command, job.proof.owner, job.proof.session, authorize, lambda: False
        )

    try:
        with authorization_scope(job.proof):
            view = read()
            authorize.assert_called_once_with()
            assert bridge.current.call_count == 2
            assert isinstance(view["head"], str) and len(view["head"]) == 64
            assert view["head"] not in (view["cursor"], packet.seal)
            assert view == {
                "status": "blocked",
                "lane": 1,
                "contacts": 0,
                "ticket": str(packet.continuation.ticket),
                "head": view["head"],
                "cursor": digest(["panel-registration-v2", packet.seal]),
            }
            assert not runtime.progress(bridge, locate=True)
            for change in (
                dict(tickets=1),
                dict(positions=1),
                dict(contacts=False),
                dict(contacts=1),
                dict(scope="other"),
                dict(seal="other"),
            ):
                with pytest.raises(PermissionError):
                    read(**change)
            authorize.side_effect = PermissionError
            with pytest.raises(PermissionError):
                read()
            bridge.apply.assert_not_called()
            tx.commit.assert_not_called()
    finally:
        host.close()


def test_current_or_unknown_task_never_promotes_a_new_start(
    monkeypatch: pytest.MonkeyPatch, job: _Panel
) -> None:
    host, runtime = _host(job, monkeypatch)
    bridge = MagicMock(approval=job.bridge.approval, registration=job.packet)
    bridge.apply.return_value = "reconcile"
    bridge.release.return_value = job.release
    bridge.clock.return_value = NOW
    tx = bridge.factory.return_value.__enter__.return_value
    key = str(job.queue.ticket)
    tx.evaluation.receipts.return_value = (
        ("ticket", 0, 0, {"ticket": {"ticket": key, "binding": BOUND}}, None),
        (
            "entry",
            0,
            1,
            {"ticket": key, "kind": "panel", "head": HEAD, "evidence": BOUND},
            "not-projected",
        ),
    )
    bridge.policy.synthetic = False
    bridge.repair = None
    try:
        with authorization_scope(job.proof):
            view = runtime.progress(bridge)
            assert view and view["status"] == "blocked" and view["panel"] == "reconcile"
            assert "not-projected" not in str(view)
            bridge.apply.return_value = "accepted"
            active = runtime.progress(bridge)
            assert active and active["panel"] == "accepted"
            runtime._attention.set()
            stalled = runtime.progress(bridge)
            assert stalled and stalled["panel"] == "reconcile"
            bridge.apply.return_value = "sealed"
            assert runtime.progress(bridge, locate=True) == {"lane": 0}
            assert runtime.progress(bridge) is None
    finally:
        host.close()
    assert {call.args[0] for call in bridge.apply.call_args_list} == {"panel_status"}


def _elapsed(job: _Panel, runtime: PanelRuntime, mp: pytest.MonkeyPatch) -> list[float]:
    delays: list[float] = []

    def wait(seconds: float) -> None:
        delays.append(seconds)
        job.now += timedelta(seconds=seconds)
        if len(delays) > 5:
            pytest.fail("Unbounded pickup or wait.")

    mp.setattr(runtime._notice, "wait", wait)
    return delays


@pytest.mark.parametrize("fault", ["bind", "read", "settled"])
def test_read_failure_rechecks_same_start_then_seals_without_another_vote(
    monkeypatch: pytest.MonkeyPatch, fault: str, job: _Panel
) -> None:
    host, runtime = _host(job, monkeypatch)
    job.value = "accepted"
    runtime._held = job.worker.ticket, job.worker.agent, job.worker.lease
    delays = _elapsed(job, runtime, monkeypatch)

    def seal(*args: object) -> tuple[str, Worker]:
        assert args[3] is None and job.clock() >= job.worker.lease.until
        job.value = "sealed"
        job.scalar.return_value = None
        return "closed", job.worker

    def refresh(owner: UUID) -> None:
        assert owner == job.proof.owner and checking_session() is not None
        job.row["auth"] = "authorized"

    execute, verify, client = Mock(side_effect=seal), Mock(side_effect=refresh), Mock()
    before, after = _closing_frames(job, execute)
    frames = [before, after]
    reader = Mock(side_effect=frames if fault == "bind" else [TimeoutError(), *frames])
    monkeypatch.setattr(Successor, "position", reader)
    # The independently checked prefix is already settled. No model step remains.
    inspected = Mock(return_value=Finding("answered", False, 0, 15000, "none"))
    monkeypatch.setattr(experiment_panel_worker, "inspect", inspected)
    independent = Mock()
    monkeypatch.setattr(experiment_panel_worker, "independent", independent)
    monkeypatch.setattr(Journal, "read", Mock(return_value=before.journal))

    def snapshot() -> Snapshot:
        job.row["auth"] = "verification_required"
        if fault == "settled":
            return before.snapshot
        raise TimeoutError

    monkeypatch.setattr(Bridge, "snapshot", Mock(side_effect=snapshot))
    binds = 0

    def bind(
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> Successor:
        nonlocal binds
        binds += 1
        if binds == 1 and fault == "bind":
            job.row["auth"] = "verification_required"
            raise ConnectionError
        return host._panel_lane(owner, session, authorize, cancelled)

    failure = Mock()
    try:
        runtime._listen(job.engine, bind, client, verify, failure)
        assert not runtime._attention.is_set()
    finally:
        host.close()
    assert delays == [1.0, 59.0]
    assert job.value == "sealed" and binds == 2
    assert failure.call_count == int(fault == "bind")
    assert independent.call_count == int(fault == "settled")
    assert all(
        "study_panel_status(" in str(s.execute.call_args.args[0]) for s in job.sessions
    )
    verify.assert_called_once_with(job.proof.owner)
    execute.assert_called_once()
    client.assert_not_called()
    assert current_authorization() is None and checking_session() is None


@pytest.mark.parametrize(
    "fault",
    [
        "spent",
        "unsure",
        "revoked",
        "denied",
        "expired",
        "drift",
        "blocked",
        "exhausted",
        "reserved",
    ],
)
def test_only_a_proven_eligible_pickup_can_resume(
    monkeypatch: pytest.MonkeyPatch, fault: str, job: _Panel
) -> None:
    host, runtime = _host(job, monkeypatch)
    job.now = job.worker.lease.until
    job.value = "accepted"
    delays = _elapsed(job, runtime, monkeypatch)
    verify = Mock(side_effect=PermissionError)
    client, failure = Mock(), Mock()
    count = 0

    def resume(*args: object, **kwargs: object) -> Result:
        nonlocal count
        count += 1
        assert kwargs["previous"] is None
        if fault == "spent":
            return Result("reconcile", Finding("checked", False, 1, None, "none"))
        if fault == "unsure":
            job.value = "reconcile"
        if fault == "revoked":
            job.scalar.return_value = None
        if fault == "denied":
            job.row["auth"] = "verification_required"
        if fault == "expired":
            job.now = job.until
        if fault == "drift":
            job.row["session_idle_deadline"] = (NOW + timedelta(minutes=16)).isoformat()
        if fault == "blocked":
            return Result("blocked")
        if fault == "reserved":
            if count == 2:
                return Result("complete")
            return Result("reconcile", Finding("reserved", False, 1, None, "none"))
        return Result("reconcile")

    monkeypatch.setattr(experiment_panel_queue, "resume", resume)
    try:
        runtime._listen(job.engine, host._panel_lane, client, verify, failure)
        assert count == {"reserved": 2, "exhausted": 3}.get(fault, 1)
        if fault == "exhausted":
            assert delays == [1.0, 3.0]
            failure.assert_called_once()
        if fault in ("spent", "blocked"):
            assert not delays
        assert verify.call_count == int(fault == "denied")
        assert runtime._attention.is_set() == (fault not in ("reserved", "expired"))
        client.assert_not_called()
    finally:
        host.close()
