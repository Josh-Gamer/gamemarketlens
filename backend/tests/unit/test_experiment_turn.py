"""Synthetic cross-consumer grants. Never use a provider or a live key."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from threading import Lock
from typing import TYPE_CHECKING, Any, get_args
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_authentication as auth
from game_market_intel.services import experiment_turn as gate
from game_market_intel.services.experiment_availability import Feature
from game_market_intel.services.experiment_quiescence import Consumer
from game_market_intel.services.experiment_token_custody import Scope

if TYPE_CHECKING:
    from test_experiment_authentication import PATH, empty, mandate, simulate
    from test_experiment_availability import END, NOW, fixture, register
    from test_experiment_token_custody import SYNTHETIC, Rig
else:
    from tests.unit.test_experiment_authentication import PATH, empty, mandate, simulate
    from tests.unit.test_experiment_availability import END, NOW, fixture, register
    from tests.unit.test_experiment_token_custody import SYNTHETIC, Rig


def assignment(feature: Feature) -> gate.Assignment:
    b = fixture(feature, 1, "success").binding
    return gate.Assignment(
        account=UUID(int=1),
        fleet=digest("observed workers"),
        generation=digest("first deployment"),
        ticket=mandate(1, register()).model_copy(update={"binding": b}),
        consumer=Consumer(
            environment=b.environment,
            deployment=b.deployment,
            worker=b.worker,
            features=(feature,),
        ),
    )


class Memory:
    def __init__(self, feature: Feature = "lookup") -> None:
        subject = assignment(feature)
        self.state = gate.Snapshot(
            at=NOW,
            journal=empty(),
            control=gate.Control(
                assignment=subject.key,
                revision=1,
                review=register().key,
                enabled=True,
                cleanup=True,
                remaining=4,
                ceiling=25,
                seal=None,
            ),
        )
        self.turn = gate.Turn(self, subject, register())
        self.lock = Lock()
        self.egress = Lock()
        self.after: Callable[[], None] | None = None
        self.sent = 0

    @asynccontextmanager
    async def handoff(self, application: str) -> AsyncIterator[gate.Snapshot]:
        if not self.egress.acquire(blocking=False):
            raise gate.Unconfirmed()
        try:
            yield self.read(application)
        finally:
            self.egress.release()

    def change(self, **controls: Any) -> None:
        if self.egress.locked():
            raise gate.Unconfirmed()
        c = self.state.control
        updated = c.model_copy(update={**controls, "revision": c.revision + 1})
        self.state = self.state.model_copy(update={"control": updated})

    def read(self, application: str) -> gate.Snapshot:
        assert self.state.journal.application == application
        with self.lock:
            return gate.Snapshot.model_validate_json(self.state.model_dump_json())

    def commit(
        self, application: str, decide: Callable[[gate.Snapshot], gate.Snapshot]
    ) -> gate.Snapshot:
        assert self.state.journal.application == application
        with self.lock:
            if self.egress.locked():
                raise gate.Unconfirmed()
            confirmed = self.state = decide(self.state)
            if self.after:
                self.after()
            return confirmed

    async def send(self) -> int:
        current = self.read(self.turn.application)
        assert auth.is_request(current.journal.events[-1].phase)
        self.sent += 1
        return self.sent

    def advance(self, phase: auth.Phase) -> None:
        now = self.state.key
        binding = self.turn.assignment.ticket.binding
        proof = digest([binding.operation, phase])
        if auth.is_request(phase):
            asyncio.run(self.turn.perform(now, phase, proof, self.send))
        else:
            expiry = END if phase in ("granted", "validated") else None
            self.turn.record(now, phase, proof, until=expiry)

    def issue(self) -> None:
        for phase in PATH[:3]:
            self.advance(phase)

    def seal(self) -> None:
        # A successful independent custody read is required before validation.
        rig = Rig()
        journal = self.state.journal
        claim = self.turn.assignment
        scope = Scope(
            account=claim.account,
            mandate=claim.ticket,
            issue=journal.events[1].receipt,
        )
        rig.store.scope = rig.scope = scope
        rig.store.journal = journal.model_copy(update={"events": journal.events[:2]})
        saved = rig.receive()
        assert saved.stage == "sealed" and rig.store.read(scope.key) == saved
        self.change(
            seal=gate.Seal(
                scope=scope.key,
                proof=digest(["confirmed", scope.key]),
                until=saved.until,
            )
        )


@pytest.mark.parametrize("feature", get_args(Feature.__value__))
def test_all_bound_routes_share_one_turn(feature: Feature) -> None:
    store = Memory(feature)
    store.issue()
    with pytest.raises(gate.Unconfirmed):
        store.advance("validating")
    assert store.sent == 1
    store.seal()
    for phase in PATH[3:]:
        store.advance(phase)
    result = store.read(store.turn.application)
    assert tuple(e.phase for e in result.journal.events) == PATH
    assert result.control.remaining == 0 and store.sent == 4
    assert SYNTHETIC not in result.model_dump_json().encode()
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")


def test_concurrent_claim_and_cancelled_or_lost_response() -> None:
    store = Memory()
    store.advance("reserved")
    pin = store.state.key

    async def compete() -> None:
        attempts = [
            store.turn.perform(pin, "issuing", digest(i), store.send) for i in (1, 2)
        ]
        results = await asyncio.gather(*attempts, return_exceptions=True)
        assert results.count(1) == 1
        assert sum(isinstance(r, gate.Unconfirmed) for r in results) == 1

    asyncio.run(compete())
    assert store.sent == 1
    store.advance("unknown")
    with pytest.raises(gate.Unconfirmed):
        store.advance("issuing")
    assert store.sent == 1 and store.state.control.remaining == 3

    async def interrupted() -> int:
        raise asyncio.CancelledError

    store = Memory()
    store.advance("reserved")
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            store.turn.perform(store.state.key, "issuing", digest(2), interrupted)
        )
    with pytest.raises(gate.Unconfirmed):
        store.advance("issuing")
    assert store.state.journal.events[-1].phase == "issuing"


@pytest.mark.parametrize("fault", ("ack", "revoke", "deadline", "worker", "review"))
def test_commit_then_stop_never_reissues(fault: str) -> None:
    store = Memory()
    store.advance("reserved")

    def interrupt() -> None:
        if fault == "ack":
            raise TimeoutError(SYNTHETIC)
        if fault == "deadline":
            store.state = store.state.model_copy(update={"at": END})
        elif fault == "worker":
            store.change(assignment=digest("retired"))
        elif fault == "review":
            store.change(review=digest("changed"))
        else:
            store.change(enabled=False)

    store.after = interrupt
    with pytest.raises(gate.Unconfirmed) as lost:
        store.advance("issuing")
    assert SYNTHETIC not in str(lost.value).encode()
    store.after = None
    observed = store.read(store.turn.application)
    assert observed.journal.events[-1].phase == "issuing"
    assert observed.control.remaining == 3 and store.sent == 0
    store.turn = replace(store.turn)
    with pytest.raises(gate.Unconfirmed):
        store.advance("issuing")
    assert store.sent == 0


def test_seal_and_withdrawal_do_not_grant_or_erase_cleanup() -> None:
    for bad in (
        {"scope": digest("foreign")},
        {"until": NOW + timedelta(seconds=2)},
        {"proof": "0" * 64},
    ):
        store = Memory()
        store.issue()
        store.seal()
        seal = store.state.control.seal
        assert seal
        store.change(seal=seal.model_copy(update=bad))
        with pytest.raises(gate.Unconfirmed):
            store.advance("validating")
        assert store.sent == 1

    store = Memory()
    store.issue()
    store.seal()
    store.advance("validating")
    store.advance("validated")
    store.change(enabled=False)
    with pytest.raises(gate.Unconfirmed):
        store.advance("querying")
    store.advance("cleanup")
    store.advance("revoking")
    store.advance("unknown")
    assert store.sent == 3
    with pytest.raises(gate.Unconfirmed):
        store.advance("revoking")
    assert store.state.journal.events[-1].phase == "unknown"


def test_reject_foreign_control_or_unresolved_predecessor() -> None:
    store = Memory()
    claim = store.turn.assignment
    for alteration in (
        {"account": UUID(int=2)},
        {"generation": digest("new deployment")},
        {"fleet": digest("retiring")},
        {"consumer": assignment("reference").consumer},
    ):
        changed = replace(store.turn, assignment=claim.model_copy(update=alteration))
        with pytest.raises(gate.Unconfirmed):
            changed.record(store.state.key, "reserved", digest("new"))
    with pytest.raises(PermissionError):
        store.turn.record(store.state.key, "issuing", digest("no sender"))
    store.change(remaining=3)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    store.change(remaining=4, cleanup=False)
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    store.change(cleanup=True)
    incident = simulate(
        empty(), mandate(2, register()), register(), "reserved", "issuing", "unknown"
    )
    store.state = store.state.model_copy(update={"journal": incident})
    with pytest.raises(gate.Unconfirmed):
        store.advance("reserved")
    assert store.state.journal.events == incident.events and not store.sent


@pytest.mark.parametrize("stage", ["issuing", "validating", "querying", "revoking"])
def test_late_resume_retains_marker_without_sending(
    monkeypatch: pytest.MonkeyPatch, stage: auth.Send
) -> None:
    store = Memory()
    for phase in PATH[: PATH.index(stage)]:
        store.advance(phase)
        if phase == "granted":
            store.seal()
    if stage != "issuing":
        seal = store.state.control.seal
        assert seal
        store.change(seal=seal.model_copy(update={"until": NOW + timedelta(seconds=6)}))
    prior = store.sent
    wait = {"issuing": 57.0, "revoking": 6.0}.get(stage, 3.0)
    times = iter((0.0, wait))
    with monkeypatch.context() as patch:
        patch.setattr(gate, "monotonic", lambda: next(times))
        with pytest.raises(gate.Unconfirmed, match="Time exhausted"):
            store.advance(stage)
    marker = store.state
    assert marker.journal.events[-1].phase == stage
    assert marker.control.remaining == 3 - prior
    with pytest.raises(gate.Unconfirmed):
        store.advance(stage)
    assert store.state == marker and store.sent == prior


@pytest.mark.parametrize("stage", ["issuing", "validating", "querying", "revoking"])
@pytest.mark.parametrize("fault", ["scope", "withdrawal", "read"])
def test_change_after_independent_confirmation_stops_handoff(
    monkeypatch: pytest.MonkeyPatch, stage: auth.Send, fault: str
) -> None:
    store = Memory()
    for phase in PATH[: PATH.index(stage)]:
        store.advance(phase)
        if phase == "granted":
            store.seal()
    prior = store.sent
    read = store.read
    calls = 0

    def interrupt(application: str) -> gate.Snapshot:
        nonlocal calls
        calls += 1
        confirmed = read(application)
        if calls == 1:
            if fault == "scope":
                store.change(assignment=digest("retired"))
            elif fault == "withdrawal":
                store.change(cleanup=False)
        elif fault == "read":
            raise TimeoutError(SYNTHETIC)
        return confirmed

    with monkeypatch.context() as patch:
        patch.setattr(store, "read", interrupt)
        with pytest.raises(gate.Unconfirmed) as caught:
            store.advance(stage)
    assert SYNTHETIC not in str(caught.value).encode()
    marker = store.state
    assert marker.journal.events[-1].phase == stage
    assert marker.control.remaining == 3 - prior
    with pytest.raises(gate.Unconfirmed):
        store.advance(stage)
    assert store.state == marker and store.sent == prior


def test_handoff_excludes_a_competing_cut_and_always_releases() -> None:
    store = Memory()
    store.advance("reserved")
    turn = store.turn

    async def handoff() -> int:
        await asyncio.sleep(0)
        with pytest.raises(gate.Unconfirmed):
            store.change(enabled=False)
        with pytest.raises(gate.Unconfirmed):
            async with store.handoff(turn.application):
                pytest.fail("second sender admitted")
        return await store.send()

    result = asyncio.run(
        turn.perform(store.state.key, "issuing", digest("one send"), handoff)
    )
    assert result == 1 and not store.egress.locked()
    store.change(enabled=False)
    assert store.state.journal.events[-1].phase == "issuing"


def test_structurally_invalid_history_cannot_prove_closure() -> None:
    """Reject a forged tail before checking cleanup."""
    rev = register()
    book = simulate(empty(), mandate(1, rev), rev, *PATH)
    events = book.events
    for index, change in (
        (0, {"phase": "closed"}),
        (3, {"operation": digest("other")}),
        (5, {"mandate": digest("different")}),
        (6, {"at": NOW - timedelta(seconds=1)}),
        (7, {"receipt": events[0].receipt}),
        (4, {"valid_until": END + timedelta(seconds=1)}),
        (4, {"valid_until": None}),
    ):
        modified = list(events)
        modified[index] = events[index].model_copy(update=change)
        with pytest.raises(ValueError):
            auth.Journal(application=book.application, events=tuple(modified))
    for omitted in range(len(events) - 1):
        with pytest.raises(ValueError):
            auth.Journal(
                application=book.application,
                events=events[:omitted] + events[omitted + 1 :],
            )
