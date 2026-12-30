"""One local custody parent, two worker identities and four synthetic tasks."""

from __future__ import annotations

import asyncio
import pickle
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Event, Lock, Thread, current_thread
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from starlette.types import Message
from test_standing_choice_client import Pair

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api.bff_choice_endpoint import Receiver
from game_market_intel.api.bff_standing_handoff import ServiceRound
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools import standing_choice_client as local
from tools import standing_choice_parent as custody
from tools.standing_choice_parent import ChoiceParent, Readback
from tools.standing_inventory import Phase
from tools.standing_schedule import Cycle


class Ticks(Event):
    """Advance the supervisor's wait without replacing its live checks or send."""

    def __init__(self) -> None:
        super().__init__()
        self.ready = Event()
        self.tick = Event()
        self.period = timedelta()

    def wait(self, timeout: float | None = None) -> bool:
        assert timeout is not None and timeout > 0
        self.period = timedelta(seconds=timeout)
        self.ready.set()
        self.tick.wait()
        self.tick.clear()
        return self.is_set()

    def set(self) -> None:
        super().set()
        self.tick.set()
        self.ready.set()


class Host:
    def __init__(self, pair: Pair) -> None:
        self.pair = pair
        self.holder = uuid4()
        self.approved = True
        self.defect = ""
        batch = pair.batch
        self.snapshot, _ = batch.restart(1)
        watch = replace(
            self.snapshot.watch, reader=lambda: self.snapshot.watch.reader()
        )
        self.cycle = replace(batch.base, watch=watch)
        batch.client.clear()
        self.parent = ChoiceParent(
            pair.config,
            approved=lambda cfg: self.approved and cfg == pair.config,
            stopped=pair.stopped,
            now=pair.now,
            authorize=pair.authorize,
            live=lambda who: pair.live and who == self.holder,
            readback=self.read,
        )
        public, plan = self.parent.public_binding()
        pair.public = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public))
        self.service = Receiver(pair.config.origin, public, plan, now=pair.now)
        b = pair.config.binding
        scope = ServiceRound(
            b.window, b.trial, b.build, owner_pin(b.build, b.trial, b.owner), b.boot
        )
        self.service.bind(scope, lambda: pair.live)
        self.numbers: list[int] = []
        self.last = pair.now()

    def read(self, who: UUID) -> Readback | None:
        if who != self.holder or self.defect == "missing":
            return None
        batch = self.pair.batch
        return Readback(
            "a" * 64 if self.defect == "receipt" else self.service.receipt(),
            "b" * 64 if self.defect == "reviewed" else batch.base.reviewed,
            "c" * 64 if self.defect == "login" else batch.tasks[0].login,
            batch.base.opening if self.defect == "stale" else batch.rig.head,
        )

    def attach(self, previous: UUID | None = None, *, retired: bool = True) -> Cycle:
        batch = self.pair.batch
        return self.parent.bind(
            self.cycle,
            holder=self.holder,
            audit=lambda task: batch.owner.get(task.ordinal),
            eligibility=batch.grants.get,
            previous=previous,
            retired=(lambda who: retired and who == previous) if previous else None,
        )

    def signal(self, body: bytes) -> bytes:
        messages: list[Message] = []

        async def send(message: Message) -> None:
            messages.append(message)

        asyncio.run(self.service.respond(body, send))
        start, reply = messages
        assert start["type"] == "http.response.start" and start["status"] == 200
        assert reply["type"] == "http.response.body"
        answer = reply["body"]
        assert isinstance(answer, bytes)
        number, issued, _ = presence.read(
            body, self.pair.public, self.service.receipt()
        )
        self.numbers.append(number)
        self.last = issued
        # Drop the acknowledgement only after the server has verified the frame.
        return b"" if self.defect == "lost" else answer

    def active(self, cycle: Cycle, n: int, phase: Phase = "before") -> bool:
        task = self.pair.batch.tasks[n - 1]
        when = task.submitted if phase == "before" else task.received
        assert when is not None
        until = when + timedelta(seconds=1)
        ticks = self.parent._closed
        assert isinstance(ticks, Ticks) and ticks.ready.wait(3)
        # Defer the final independent readback by one supervisor interval so
        # the successor also crosses a renewal on the original sequence.
        delay = ticks.period if n == 4 and phase == "after" else timedelta()
        until += delay
        while not ticks.is_set() and self.last + ticks.period <= until:
            self.pair.batch.rig.at = self.last + ticks.period
            ticks.ready.clear()
            ticks.tick.set()
            assert ticks.ready.wait(3) and not ticks.is_set()
            assert self.last == self.pair.now()
        self.pair.position = n
        self.snapshot, intent = self.pair.batch.restart(n, phase)
        assert self.pair.now() + delay == until
        self.pair.batch.rig.at = until
        job = intent.key(cycle.watch.binding)
        return cycle.active(cycle.admission.target, intent.lane, job, phase)


def test_presence_failure_precedes_key_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    slot = Lock()
    monkeypatch.setattr(local, "_PROCESS_SLOT", slot)
    pair = Pair(tmp_path)
    error = ValueError("invalid presence")

    def refuse(*args: object) -> None:
        raise error

    monkeypatch.setattr(custody, "Presence", refuse)
    try:
        with pytest.raises(Unsettled) as caught:
            Host(pair)
        assert caught.value.__context__ is error
        assert not slot.locked() and not pair.calls
        pair.batch.rig.authority.assert_not_called()
    finally:
        if not pair.stopped.done():
            pair.stopped.set_result(None)
        pair.batch.rig.clean()


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Host]:
    # Only the fixture models a fresh parent. No transport opens a socket.
    monkeypatch.setattr(local, "_PROCESS_SLOT", Lock())
    pair = Pair(tmp_path)
    initial = pair.now()

    def clock() -> float:
        return 100.0 + (pair.now() - initial).total_seconds()

    def post(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert origin == pair.config.origin and 0 < remaining() <= 8
        if body[64:].startswith(presence.PREFIX):
            return case.signal(body)
        return pair.exchange(origin, body, remaining)

    monkeypatch.setattr(local, "monotonic", clock)
    monkeypatch.setattr(custody, "monotonic", clock)
    monkeypatch.setattr(presence, "monotonic", clock)
    monkeypatch.setattr(custody, "Event", Ticks)
    monkeypatch.setattr(local, "post_once", post)
    case = Host(pair)
    try:
        yield case
    finally:
        case.parent.close()
        case.service.close()
        if not pair.stopped.done():
            pair.stopped.set_result(None)
        pair.batch.rig.clean()


def test_first_signal_unconfirmed_cannot_start_or_repeat(host: Host) -> None:
    host.defect = "lost"
    with pytest.raises(Unsettled):
        host.attach()
    assert host.parent.closed
    first = host.parent.failure
    assert first == local.ChoiceFailure(
        "presence",
        "acknowledgement",
        "unsettled",
        "unknown",
        None,
        8000,
        1,
        0,
        8_000_000,
        milestones=(0, 0, 0, 0),
    )
    host.defect = ""
    with pytest.raises(Unsettled):
        host.attach()
    assert host.parent.failure is first
    assert host.numbers == [1]
    assert not host.pair.calls
    host.pair.batch.rig.authority.assert_not_called()


def test_one_parent_revalidates_entire_prefix_after_transfer(host: Host) -> None:
    assert host.parent.check(supervisor_alive=True)
    first = host.attach()
    assert host.parent.failure is None
    assert host.numbers == [1]
    with pytest.raises(Unsettled):
        host.parent.public_binding()
    for n in (1, 2, 3):
        assert host.active(first, n)
        assert host.active(first, n, "after")
    assert host.pair.calls == [2]
    count = len(host.numbers)
    assert count > 1
    old, host.holder = host.holder, uuid4()
    successor = host.attach(old)
    assert len(host.numbers) == count
    with pytest.raises(Unsettled):
        host.attach(old)
    assert not host.active(first, 4)
    assert host.active(successor, 4)
    assert host.active(successor, 4, "after")
    assert host.active(successor, 4, "after")
    assert host.parent.check(supervisor_alive=True)
    assert host.pair.calls == [2, 4]
    assert len(host.numbers) > count
    assert host.numbers == list(range(1, len(host.numbers) + 1))
    assert host.pair.batch.rig.head.reserved == (44, 11673600)
    host.parent.close()
    assert host.parent.closed
    assert not host.active(successor, 4, "after")
    assert host.pair.calls == [2, 4]


@pytest.mark.parametrize("defect", ["missing", "receipt", "reviewed", "prebound"])
def test_no_binding_without_independent_startup(host: Host, defect: str) -> None:
    host.defect = defect
    if defect == "prebound":
        host.cycle = host.snapshot
    with pytest.raises(Unsettled):
        host.attach()
    assert host.parent.closed
    if defect != "prebound":
        assert host.parent.failure == local.ChoiceFailure(
            "bind", "readback", "unsettled", "not_started", None, None
        )
    assert not host.numbers and not host.pair.calls


@pytest.mark.parametrize("defect", ["login", "stale", "receipt", "authority"])
def test_recheck_before_transfer_and_never_reopen(host: Host, defect: str) -> None:
    bound = host.attach()
    assert host.active(bound, 1, "after")
    host.defect = defect
    authority = host.pair.batch.rig.authority
    authority.return_value = defect != "authority"
    assert not host.active(bound, 2)
    assert host.parent.closed
    host.defect = ""
    authority.return_value = True
    assert not host.active(bound, 2)
    assert not host.pair.calls


@pytest.mark.parametrize("defect", ["unproven", "login", "missing", "receipt"])
def test_invalid_successor_stops_without_second_read(host: Host, defect: str) -> None:
    first = host.attach()
    assert host.active(first, 2)
    assert host.active(first, 2, "after")
    old, host.holder = host.holder, uuid4()
    host.defect = defect
    with pytest.raises(Unsettled):
        host.attach(old, retired=defect != "unproven")
    assert host.parent.closed
    assert host.pair.calls == [2]


def test_failed_scheduling_preserves_first_cause(
    host: Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    host.attach()
    ticks = host.parent._closed
    assert isinstance(ticks, Ticks) and ticks.ready.wait(3)

    def fail() -> float:
        raise TimeoutError("sentinel")

    monkeypatch.setattr(host.parent._client, "next_signal_delay", fail)
    host.pair.batch.rig.at = host.last + ticks.period
    ticks.ready.clear()
    ticks.tick.set()
    assert ticks.ready.wait(3) and ticks.is_set()
    assert host.numbers == [1, 2]
    assert host.parent.failure == local.ChoiceFailure(
        "presence", "schedule", "timeout", "not_started", None, None
    )


@pytest.mark.parametrize("reason", ["signal", "approval", "supervisor", "live"])
def test_idle_shutdown_closes_both_without_another_request(
    host: Host, reason: str
) -> None:
    bound = host.attach()
    assert host.active(bound, 2)
    assert not host.parent.closed
    if reason == "signal":
        host.pair.stopped.set_result(None)
        assert host.parent.closed
    elif reason == "approval":
        host.approved = False
    elif reason == "live":
        host.pair.live = False
    assert not host.parent.check(supervisor_alive=reason != "supervisor")
    assert host.parent.closed
    assert not host.active(bound, 2, "after")
    assert host.pair.calls == [2]


@pytest.mark.parametrize(
    "result", ["accepted", "lost", "late", "withdrawn", "expired", "supervisor"]
)
def test_transfer_during_renewal(
    host: Host, result: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = host.attach()
    for n in (1, 2, 3):
        assert host.active(first, n)
        assert host.active(first, n, "after")
    pair = host.pair
    head = pair.batch.rig.head
    ticks = host.parent._closed
    assert isinstance(ticks, Ticks) and ticks.ready.wait(3)
    arrived, release = Event(), Event()
    original = host.signal
    count = len(host.numbers)

    running: list[Thread] = []

    def paused(body: bytes) -> bytes:
        running.append(current_thread())
        reply = original(body)
        arrived.set()
        assert release.wait(4)
        return b"" if result == "lost" else reply

    monkeypatch.setattr(host, "signal", paused)
    pair.batch.rig.at = host.last + ticks.period
    ticks.ready.clear()
    ticks.tick.set()
    assert arrived.wait(3)
    try:
        old, host.holder = host.holder, uuid4()
        successor = host.attach(old)
        with pytest.raises(Unsettled):
            host.attach(old)
        assert host.numbers == list(range(1, count + 2))
        assert not host.parent._current(old)
        if result in ("late", "expired"):
            pair.batch.rig.at += timedelta(seconds=8 if result == "late" else 25)
        elif result == "withdrawn":
            pair.stopped.set_result(None)
        elif result == "supervisor":
            assert not host.parent.check(supervisor_alive=False)
        if result in ("withdrawn", "supervisor", "expired"):
            assert not host.parent.check(supervisor_alive=True)
            assert host.parent.closed
    finally:
        release.set()
    assert ticks.ready.wait(3)
    assert pair.batch.rig.head == head and pair.calls == [2]
    if result == "accepted":
        assert host.parent.check(supervisor_alive=True)
        assert host.parent._current(host.holder)
        assert not host.parent.closed
        assert successor is not first
    else:
        assert ticks.is_set() and host.parent.closed
        with pytest.raises(Unsettled):
            host.attach(host.holder)
    host.parent.close()
    assert len(running) == 1
    running[0].join(3)
    assert not running[0].is_alive()
    assert host.numbers == list(range(1, count + 2))
    assert pair.batch.rig.head == head and pair.calls == [2]


@pytest.mark.parametrize("state", ["ok", "withdrawn"])
def test_one_transfer_waits_for_renewal_readback(
    host: Host, state: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = host.attach()
    for n in (1, 2, 3):
        assert host.active(first, n)
        assert host.active(first, n, "after")
    parent = host.parent
    previous, successor = host.holder, uuid4()
    head = host.pair.batch.rig.head
    entered, proceed, waiting = Event(), Event(), Event()
    read, live = parent._readback, parent._live
    ticks = parent._closed
    assert isinstance(ticks, Ticks) and ticks.ready.wait(3)
    count = len(host.numbers)

    def blocked(who: UUID) -> Readback | None:
        if who == previous:
            entered.set()
            assert proceed.wait(5)
        return read(who)

    def current(who: UUID) -> bool:
        if who == successor:
            host.holder = successor
        return live(who)

    def transfer() -> None:
        try:
            parent.bind(
                host.cycle,
                holder=successor,
                audit=lambda task: host.pair.batch.owner.get(task.ordinal),
                eligibility=host.pair.batch.grants.get,
                previous=previous,
                retired=lambda old: old == previous,
            )
            results.append(True)
        except Unsettled:
            results.append(False)

    switch = parent._switch

    class Observed:
        def __enter__(self) -> None:
            switch.acquire()

        def __exit__(self, *args: object) -> None:
            switch.release()

        def acquire(self, *, blocking: bool = True, timeout: float = -1) -> bool:
            if timeout > 0:
                waiting.set()
            return switch.acquire(blocking, timeout)

        def release(self) -> None:
            switch.release()

    results: list[bool] = []
    worker = Thread(target=transfer)
    monkeypatch.setattr(parent, "_readback", blocked)
    monkeypatch.setattr(parent, "_live", current)
    monkeypatch.setattr(parent, "_switch", Observed())
    host.pair.batch.rig.at = host.last + ticks.period
    ticks.ready.clear()
    ticks.tick.set()
    assert entered.wait(3)
    worker.start()
    try:
        assert waiting.wait(3)
        assert parent._binding.locked() and switch.locked()
        with pytest.raises(Unsettled):
            host.attach(previous)
        if state == "withdrawn":
            host.pair.stopped.set_result(None)
    finally:
        proceed.set()
        worker.join(5)
    assert not worker.is_alive() and results == [state == "ok"]
    assert ticks.ready.wait(3)
    assert not parent._current(previous)
    if state == "ok":
        assert parent._current(successor) and parent.failure is None
        assert host.numbers == list(range(1, count + 2))
    else:
        assert parent.closed and len(host.numbers) == count
    assert host.pair.batch.rig.head == head and host.pair.calls == [2]


def test_wait_expiry_shuts_down_without_a_second_claim(
    host: Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    host.attach()
    parent = host.parent
    ticks = parent._closed
    assert isinstance(ticks, Ticks) and ticks.ready.wait(3)
    original = host.holder
    host.holder = uuid4()

    class Busy:
        def acquire(self, *, blocking: bool = True, timeout: float = -1) -> bool:
            if blocking:
                assert timeout == 8
                host.pair.batch.rig.at += timedelta(seconds=timeout)
            return False

    binding = parent._binding

    class Gate:
        def acquire(self, *, blocking: bool) -> bool:
            return binding.acquire(blocking=blocking)

        def release(self) -> None:
            assert ticks.is_set()
            binding.release()

    monkeypatch.setattr(parent, "_binding", Gate())
    monkeypatch.setattr(parent, "_switch", Busy())
    with pytest.raises(Unsettled):
        host.attach(original)
    first = parent.failure
    assert first is not None and first.stage == "handover_wait"
    assert first.reason == "timeout" and first.write == "not_started"
    assert (first.elapsed_us, first.remaining_us) == (8_000_000, 0)
    assert parent.closed and not binding.locked()
    assert host.numbers == [1] and not host.pair.calls


def test_renewal_rejected_before_signing_has_no_assigned_sequence(host: Host) -> None:
    host.attach()
    parent = host.parent
    ticks = parent._closed
    assert isinstance(ticks, Ticks) and ticks.ready.wait(3)
    host.defect = "missing"
    host.pair.batch.rig.at = host.last + ticks.period
    ticks.ready.clear()
    ticks.tick.set()
    assert ticks.ready.wait(3) and ticks.is_set()
    first = parent.failure
    assert first is not None and first.stage == "authorize"
    assert first.proposed == 2 and first.sequence is None
    assert first.write == "not_started" and first.remaining_us == 8_000_000
    assert parent.closed and host.numbers == [1] and not host.pair.calls


def test_private_parent_and_observations_cannot_be_serialized(host: Host) -> None:
    observation = host.read(host.holder)
    assert observation is not None
    for value in (observation, host.parent):
        with pytest.raises(TypeError):
            pickle.dumps(value)
    with pytest.raises(Unsettled):
        Host(host.pair)
    assert not host.pair.calls
