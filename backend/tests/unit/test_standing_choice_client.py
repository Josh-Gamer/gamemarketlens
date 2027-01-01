"""Local transport doubles and the existing synthetic two-profile batch."""

from __future__ import annotations

import pickle
import ssl
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event, Lock
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from test_standing_choice import _proofs
from test_standing_profile_choices import Batch

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api.bff_standing_handoff import SelectionEvent
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools import standing_choice_client as local
from tools.standing_choice import WitnessedChoice
from tools.standing_handoff import ChoiceHold

_ORIGIN = "https://synthetic.example.org"


class Pair:
    def __init__(self, home: Path) -> None:
        self.batch = Batch(home, timedelta(seconds=615))
        self.proofs = _proofs(self.batch)
        self.batch.restart(2)
        b = self.batch.base.admission.binding
        self.config = local.Configuration(b, _ORIGIN, b.window.ends, 8)
        self.stopped: Future[None] = Future()
        self.calls: list[int] = []
        self.live = True
        self.position = 2
        self.limit = b.window.ends
        self.public: Ed25519PublicKey

    def now(self) -> datetime:
        return self.batch.rig.at

    def authorize(
        self, config: local.Configuration, n: int, challenge: str, parent: UUID
    ) -> datetime:
        if (
            config != self.config
            or n != self.position
            or challenge != self.proofs[n].challenge
            or parent != self.batch.tasks[n - 1].parent
            or not self.live
        ):
            raise Unsettled()
        return min(self.limit, self.batch.tasks[n - 2].deadline)

    def start(self, transport: local.Transport | None) -> local.ChoiceClient:
        client = local.ChoiceClient(
            self.config,
            approved=lambda c: c == self.config and self.live,
            stopped=self.stopped,
            now=self.now,
            authorize=self.authorize,
            transport=transport,
        )
        key = client.public_bytes_raw()
        assert len(key) == 32
        self.public = Ed25519PublicKey.from_public_bytes(key)
        return client

    def exchange(self, origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert origin == _ORIGIN and 0 < remaining() <= 8
        n, challenge, parent, issued, cutoff = wire.verify_request(
            body, self.public, wire.commitment(self.config.binding), _ORIGIN
        )
        choice = self.proofs[n]
        assert (challenge, parent) == (choice.challenge, choice.parent)
        assert issued == self.now()
        assert cutoff == min(issued + timedelta(seconds=8), self.limit)
        self.calls.append(n)
        event = SelectionEvent(
            challenge,
            parent,
            choice.pairs,
            choice.game,
            choice.candidate,
            choice.witnessed,
        )
        return wire.encode_reply(event, body[64:])

    def read(self, client: local.ChoiceClient) -> WitnessedChoice:
        event = self.proofs[self.position]
        return client.receive(event.challenge, event.parent)


@pytest.fixture
def pair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Pair]:
    # Model one fresh parent per test without a production reset hook.
    monkeypatch.setattr(local, "_PROCESS_SLOT", Lock())
    case = Pair(tmp_path)
    try:
        yield case
    finally:
        if not case.stopped.done():
            case.stopped.set_result(None)
        case.batch.rig.clean()


@pytest.mark.parametrize(
    ("stage", "reason", "write", "status"),
    [
        ("connect", "timeout", "not_started", None),
        ("request", "io", "attempted", None),
        ("response", "io", "returned", None),
        ("headers", "unsettled", "returned", 404),
    ],
)
def test_presence_first_failure_survives_cleanup(
    pair: Pair,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    reason: str,
    write: str,
    status: int | None,
) -> None:
    conn = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", conn)
    monkeypatch.setattr(local, "monotonic", lambda: 100.0)
    link = conn.return_value
    link.close.side_effect = RuntimeError("cleanup")
    if stage == "connect":
        link.connect.side_effect = TimeoutError("sentinel")
    elif stage == "request":
        link.request.side_effect = OSError("sentinel")
    elif stage == "response":
        link.getresponse.side_effect = OSError("sentinel")
    else:
        context = link.getresponse.return_value
        context.__enter__.return_value.status = status
        context.__exit__.side_effect = RuntimeError("cleanup")
    client = pair.start(local.post_once)
    with pytest.raises(Unsettled) as caught:
        client.heartbeat(lambda: True)
    assert caught.value.__context__ is None
    first = client.failure
    count = {"connect": 2, "request": 4, "response": 5, "headers": 6}[stage]
    assert first == local.ChoiceFailure(
        "presence",
        stage,
        reason,
        write,
        status,
        8000,
        1,
        0,
        8_000_000,
        milestones=(0,) * count,
    )
    assert client.closed
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    assert client.failure is first
    conn.assert_called_once()
    link.close.assert_called_once()
    assert link.request.call_count == (0 if stage == "connect" else 1)


@pytest.mark.parametrize(
    "boundary",
    [
        "identity_closed",
        "identity_stopped",
        "identity_approval",
        "identity_binding",
        "identity_erased",
        "identity_rollback",
        "identity_expired",
        "identity_elapsed",
    ],
)
def test_presence_after_headers_preserves_first_guard(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    clock = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: clock[0])
    conn = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", conn)
    link = conn.return_value
    reply = link.getresponse.return_value.__enter__.return_value
    reply.status = 200
    link.close.side_effect = RuntimeError("cleanup")
    client = pair.start(local.post_once)

    def header(name: str, default: str | None = None) -> str | None:
        if name == "Age":
            clock[0] += 1.5
            if boundary == "identity_closed":
                client.close()
            elif boundary == "identity_stopped":
                pair.stopped.set_result(None)
            elif boundary == "identity_approval":
                pair.live = False
            elif boundary == "identity_binding":
                monkeypatch.setattr(wire, "commitment", lambda _: "0" * 64)
            elif boundary == "identity_erased":

                def approve(config: local.Configuration) -> bool:
                    client.close()
                    return config == pair.config

                monkeypatch.setattr(client, "_approved", approve)
            elif boundary == "identity_rollback":
                pair.batch.rig.at -= timedelta(microseconds=1)
            elif boundary == "identity_expired":
                pair.batch.rig.at = pair.config.until
            elif boundary == "identity_elapsed":
                clock[0] = 100.0 + (pair.config.until - pair.now()).total_seconds()
        return {"Content-Length": "64", "Content-Type": wire.MIME}.get(name, default)

    reply.getheader.side_effect = header
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    first = client.failure
    assert first is not None and first.status == 200
    assert (first.stage, first.reason, first.write) == ("body", "unsettled", "returned")
    assert first.boundary == boundary and first.identity_us == round(clock[0] * 1e6)
    assert first.elapsed_us == round((clock[0] - 100) * 1e6)
    assert client.closed
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    assert client.failure is first
    link.request.assert_called_once()
    reply.read.assert_not_called()


@pytest.mark.parametrize(
    "condition", ["live", "before_write", "after_transport", "late", "lost"]
)
def test_presence_budget_includes_ledger_and_network(
    pair: Pair,
    monkeypatch: pytest.MonkeyPatch,
    condition: str,
) -> None:
    clock = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: clock[0])
    conn = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", conn)
    link = conn.return_value
    reply = link.getresponse.return_value.__enter__.return_value
    reply.status = 200
    checks = []

    def authorize() -> bool:
        # Initial and pre-write ledger checks share one request clock.
        # Neither signing nor receiving the reply restarts it.
        clock[0] += 1.5
        checks.append(link.request.call_count)
        if condition == "before_write" and len(checks) == 2:
            return False
        if condition == "after_transport" and checks[-1]:
            return False
        if condition == "late" and checks[-1]:
            clock[0] += 4
        return True

    def request(*args: object, body: bytes, **kwargs: object) -> None:
        assert checks == [0, 0]
        clock[0] += 1
        pair.public.verify(body[:64], body[64:])
        ack = presence.acknowledgement(body[64:])
        headers = {"Content-Type": wire.MIME, "Content-Length": str(len(ack))}
        reply.getheader.side_effect = headers.get
        reply.read.return_value = ack
        if condition == "lost":
            reply.read.side_effect = TimeoutError()

    link.request.side_effect = request
    client = pair.start(local.post_once)
    if condition == "live":
        assert client.heartbeat(authorize)[0] == 1
        assert checks == [0, 0, 1]
        assert [c.args[0] for c in link.sock.settimeout.call_args_list] == [
            5.0,
            4.0,
            4.0,
        ]
    else:
        with pytest.raises(Unsettled):
            client.heartbeat(authorize)
        first = client.failure
        assert first is not None and client.closed
        assert first.milestones[:3] == (1_500_000,) * 3
        if condition != "before_write":
            assert first.milestones[3:6] == (3_000_000, 4_000_000, 4_000_000)
        if condition == "before_write":
            assert len(first.milestones) == 3
            assert (first.stage, first.write) == ("before_write", "not_started")
            assert first.status is None
        elif condition == "lost":
            assert (first.stage, first.reason) == ("body", "timeout")
        else:
            assert first.stage == "after_transport" and first.status == 200
            assert first.sequence == 1
            if condition == "late":
                assert first.reason == "timeout" and first.remaining_ms == 0
                assert first.boundary == "deadline"
                assert (first.elapsed_us, first.remaining_us) == (9_500_000, -1_500_000)
            else:
                assert first.reason == "unsettled" and first.remaining_ms == 2500
                assert first.boundary == "authority"
                assert (first.elapsed_us, first.remaining_us) == (5_500_000, 2_500_000)
        with pytest.raises(Unsettled):
            client.heartbeat(authorize)
        assert client.failure is first
    assert link.request.call_count == int(condition != "before_write")
    link.close.assert_called_once()


@pytest.mark.parametrize(
    ("renewal", "elapsed_us", "boundary"),
    [
        (False, 15_999_999, None),
        (False, 16_000_000, "deadline"),
        (True, 14_428_987, None),
        (True, 14_428_988, "prior_lease"),
    ],
)
def test_presence_budget_through_confirmation(
    pair: Pair,
    monkeypatch: pytest.MonkeyPatch,
    renewal: bool,
    elapsed_us: int,
    boundary: str | None,
) -> None:
    pair.config = replace(
        pair.config, request_timeout_seconds=12, presence_timeout_seconds=16
    )
    start = pair.now()
    monkeypatch.setattr(
        local, "monotonic", lambda: (pair.now() - start).total_seconds()
    )
    link = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", lambda *a, **kw: link)
    reply: MagicMock = link.getresponse.return_value.__enter__.return_value
    reply.status = 200
    client = pair.start(local.post_once)

    def advance(us: int) -> None:
        pair.batch.rig.at += timedelta(microseconds=us)

    def send(*args: object, body: bytes, **kwargs: object) -> None:
        pair.public.verify(body[:64], body[64:])
        ack = presence.acknowledgement(body[64:])
        headers = {"Content-Type": wire.MIME, "Content-Length": str(len(ack))}
        reply.getheader.side_effect = headers.get
        reply.read.return_value = ack

    link.request.side_effect = send
    if renewal:
        assert client.heartbeat(lambda: True)[0] == 1
        # Inject scheduling jitter after the minimum wait.
        advance(round(client.next_signal_delay() * 1_000_000) + 71_012)
    began = pair.now()

    def write(*args: object, body: bytes, **kwargs: object) -> None:
        send(body=body)
        advance(100_904)

    def headers() -> MagicMock:
        advance(1_500_000)
        return reply

    def read(size: int) -> bytes:
        advance(150_000)
        return bytes(reply.read.return_value)

    def check() -> bool:
        if pair.now() == began:
            advance(720_793)
        elif pair.now() == began + timedelta(microseconds=11_071_095):
            advance(643_592)
        else:
            advance(elapsed_us - 13_465_591)
        return True

    # Reuse the measured preparation and write costs. Response times and
    # final verification are synthetic, including an ACK at exact expiry.
    link.connect.side_effect = lambda: advance(10_350_302)
    link.request.side_effect = write
    link.getresponse.return_value.__enter__.side_effect = headers
    reply.read.side_effect = read
    if boundary is None:
        assert client.heartbeat(check)[0] == 1 + int(renewal)
        assert not client.closed
    else:
        with pytest.raises(Unsettled):
            client.heartbeat(check)
        first = client.failure
        assert first and first.status == 200 and first.stage == "after_transport"
        assert first.boundary == boundary and first.remaining_us == 0
        assert first.elapsed_us == elapsed_us
        with pytest.raises(Unsettled):
            client.heartbeat(lambda: True)
        assert client.closed and client.failure is first
    assert pair.now() - began == timedelta(microseconds=elapsed_us)
    assert link.request.call_count == 1 + int(renewal)


@pytest.mark.parametrize("delay", [6_815_120, 8_000_000])
def test_initial_authorization_cannot_restart_request(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, delay: int
) -> None:
    start = pair.now()
    monkeypatch.setattr(
        local, "monotonic", lambda: (pair.now() - start).total_seconds()
    )
    replies: list[bytes] = []

    def post(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        replies.append(presence.acknowledgement(body[64:]))
        pair.batch.rig.at += timedelta(microseconds=7_684_879)
        return replies[-1]

    def check() -> bool:
        if not replies:
            pair.batch.rig.at += timedelta(microseconds=delay)
        return True

    client = pair.start(post)
    with pytest.raises(Unsettled):
        client.heartbeat(check)
    first = client.failure
    assert client.closed and first is not None and first.boundary == "deadline"
    if delay == 8_000_000:
        assert first.remaining_us == 0 and not replies
    else:
        assert first.stage == "after_transport" and len(replies) == 1
        assert first.remaining_us == -6_499_999


@pytest.mark.parametrize("total", [None, 12])
def test_renewal_cannot_write_beyond_prior_lease(
    pair: Pair,
    monkeypatch: pytest.MonkeyPatch,
    total: int | None,
) -> None:
    pair.config = replace(pair.config, request_timeout_seconds=total)
    rig = pair.batch.rig
    start = pair.now()
    monkeypatch.setattr(
        local, "monotonic", lambda: (pair.now() - start).total_seconds()
    )
    written: list[int] = []

    def post(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        if written:
            assert remaining() == pytest.approx(4)
            rig.at += timedelta(seconds=4)
        assert remaining() > 0
        written.append(1)
        return presence.acknowledgement(body[64:])

    client = pair.start(post)
    client.heartbeat(lambda: True)
    rig.at += timedelta(seconds=21)
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    first = client.failure
    assert first is not None and first.boundary == "prior_lease"
    assert first.sequence == 2 and first.remaining_us == 0
    assert written == [1] and client.closed


@pytest.mark.parametrize(
    ("renew_at", "overall", "advance", "cause"),
    [
        (21, 60, 4, "prior_lease"),
        (16, 60, 8, "deadline"),
        (15, 21, 6, "deadline"),
        (17, 60, 8, "deadline"),
        (20, 25, 5, "deadline"),
    ],
)
@pytest.mark.parametrize("total", [None, 12])
def test_heartbeat_accept_keeps_earliest_bound(
    pair: Pair,
    total: int | None,
    monkeypatch: pytest.MonkeyPatch,
    renew_at: int,
    overall: int,
    advance: int,
    cause: str,
) -> None:
    start = pair.now()
    pair.config = replace(
        pair.config,
        until=start + timedelta(seconds=overall),
        request_timeout_seconds=total,
    )
    monkeypatch.setattr(
        local, "monotonic", lambda: (pair.now() - start).total_seconds()
    )
    replies: list[bytes] = []
    acknowledge = presence.acknowledgement

    def post(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert remaining() > 0
        replies.append(acknowledge(body[64:]))
        return replies[-1]

    def finish_checking(message: bytes) -> bytes:
        # Time elapses after post-transport revalidation, before final acceptance.
        pair.batch.rig.at += timedelta(seconds=advance)
        return acknowledge(message)

    client = pair.start(post)
    assert client.heartbeat(lambda: True)[0] == 1
    pair.batch.rig.at += timedelta(seconds=renew_at)
    monkeypatch.setattr(presence, "acknowledgement", finish_checking)
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    first = client.failure
    assert first is not None and first.stage == "accept"
    assert (first.reason, first.sequence, first.boundary) == ("timeout", 2, cause)
    assert first.remaining_us == 0 and first.elapsed_us == advance * 1_000_000
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    assert client.closed and client.failure is first and len(replies) == 2


@pytest.mark.parametrize("clock", ["utc", "monotonic"])
def test_extended_request_cannot_accept_an_eight_second_old_ack(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, clock: str
) -> None:
    pair.config = replace(pair.config, request_timeout_seconds=12)
    tick = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: tick[0])
    ack = presence.acknowledgement
    sent: list[int] = []

    def post(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert remaining() == 8
        sent.append(1)
        return ack(body[64:])

    def verify(message: bytes) -> bytes:
        if clock == "utc":
            pair.batch.rig.at += timedelta(seconds=8)
        else:
            tick[0] += 8
        return ack(message)

    client = pair.start(post)
    monkeypatch.setattr(presence, "acknowledgement", verify)
    with pytest.raises(Unsettled):
        client.heartbeat(lambda: True)
    first = client.failure
    assert first is not None and first.stage == "accept"
    assert first.boundary == "deadline" and first.remaining_us == 0
    assert client.closed and sent == [1]


def test_diagnostic_failure_cannot_change_stop(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = MagicMock(side_effect=TimeoutError("synthetic sentinel"))
    client = pair.start(transport)
    monkeypatch.setattr(client, "_record", MagicMock(side_effect=RuntimeError()))
    with pytest.raises(Unsettled) as caught:
        client.heartbeat(lambda: True)
    assert caught.value.__context__ is None
    assert client.closed and client.failure is None
    transport.assert_called_once()


def test_one_parent_two_transfers_across_workers(pair: Pair) -> None:
    client = pair.start(pair.exchange)
    holder = uuid4()
    batch = pair.batch
    hold = ChoiceHold(
        pair.config.binding,
        holder=holder,
        stopped=pair.stopped,
        now=pair.now,
        until=pair.config.until,
        live=lambda who: pair.live and who == holder,
        receive=client.receive,
    )
    try:
        for pos in (2, 4):
            pair.position = pos
            if pos == 4:
                old, holder = holder, uuid4()
                hold.transfer(old, holder, retired=lambda who: who == old)
            batch.restart(pos)
            name, profile = batch.tasks[pos - 2 : pos]
            pending = profile.model_copy(
                update={"received": None, "receipt": None, "observation": None}
            )
            reader = hold.client(holder)
            assert reader(name, pending) == pair.proofs[pos]
            assert reader(name, pending) == pair.proofs[pos]
            batch.restart(pos, "after")
            assert reader(name, profile) == pair.proofs[pos]
            assert pair.calls == [2, 4][: pos // 2]
        assert client.closed
        assert hold.client(holder)(batch.tasks[0], batch.tasks[1]) == pair.proofs[2]
        with pytest.raises(Unsettled):
            pair.read(client)
        assert pair.calls == [2, 4]
    finally:
        hold.close()


def test_only_one_nonserializable_identity(pair: Pair) -> None:
    with pytest.raises(Unsettled):
        pair.start(None)
    client = pair.start(pair.exchange)
    for value in (client, pair.config, client.receive):
        assert _ORIGIN not in repr(value)
        with pytest.raises(TypeError):
            pickle.dumps(value)
    with pytest.raises(Unsettled):
        pair.start(pair.exchange)
    assert not client.closed
    pair.stopped.set_result(None)
    assert client.closed and not pair.calls
    with pytest.raises(Unsettled):
        client.public_bytes_raw()


@pytest.mark.parametrize(
    ("choice", "signal"),
    [
        (12.001, None),
        (7, None),
        (float("nan"), None),
        (float("inf"), None),
        (True, None),
        (12, 16.001),
        (12, 7),
        (12, float("nan")),
        (12, float("inf")),
        (12, True),
    ],
)
def test_request_bound_requires_explicit_finite_duration(
    pair: Pair, choice: float, signal: float | None
) -> None:
    pair.config = replace(
        pair.config,
        request_timeout_seconds=choice,
        presence_timeout_seconds=signal,
    )
    with pytest.raises(Unsettled):
        pair.start(pair.exchange)
    assert not pair.calls


@pytest.mark.parametrize("fault", ["origin", "http", "path", "port", "time", "cycle"])
def test_preapproval_and_configuration(pair: Pair, fault: str) -> None:
    cfg = pair.config
    if fault == "cycle":
        cfg = replace(cfg, binding=replace(cfg.binding, cycle=3))
    elif fault == "time":
        cfg = replace(cfg, timeout_seconds=8.001)
    else:
        origin = {
            "origin": "https://other.example.org",
            "http": "http://synthetic.example.org",
            "path": _ORIGIN + "/",
            "port": _ORIGIN + ":443",
        }[fault]
        cfg = replace(cfg, origin=origin)
    with pytest.raises(Unsettled):
        local.ChoiceClient(
            cfg,
            approved=lambda c: fault != "origin" or c.origin == _ORIGIN,
            stopped=pair.stopped,
            now=pair.now,
            authorize=pair.authorize,
            transport=pair.exchange,
        )
    assert not pair.calls


@pytest.mark.parametrize(
    "fault", ["pid", "ordinal", "duplicate-task", "duplicate-name"]
)
def test_no_cross_parent_or_replay(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    client = pair.start(pair.exchange)
    prior = pair.proofs[2]
    if fault == "pid":
        with monkeypatch.context() as scoped:
            scoped.setattr(local, "getpid", lambda: -1)
            with pytest.raises(Unsettled):
                pair.read(client)
        assert not pair.calls
    elif fault == "ordinal":
        pair.position = 4
        with pytest.raises(Unsettled):
            pair.read(client)
        assert not pair.calls
    else:
        assert pair.read(client) == prior
        pair.position = 4
        pair.batch.restart(4)
        other = pair.proofs[4]
        with pytest.raises(Unsettled):
            if fault == "duplicate-task":
                client.receive(other.challenge, prior.parent)
            else:
                client.receive(prior.challenge, other.parent)
        assert pair.calls == [2]
    assert client.closed


def test_tighter_deadline_is_signed(pair: Pair) -> None:
    pair.limit = pair.now() + timedelta(seconds=3)
    assert pair.read(pair.start(pair.exchange)) == pair.proofs[2]
    assert pair.calls == [2]


def test_shortened_before_signing(pair: Pair, monkeypatch: pytest.MonkeyPatch) -> None:
    send = MagicMock()
    client = pair.start(send)
    original = wire.request_bytes
    event = pair.proofs[2]
    message = original(
        pair.config.binding,
        _ORIGIN,
        2,
        event.challenge,
        event.parent,
        pair.now(),
        cutoff=pair.now() + timedelta(seconds=8),
    )

    def shorten(*args: object, **kwargs: object) -> bytes:
        pair.limit = pair.now() + timedelta(seconds=3)
        return message

    wrapped = MagicMock(side_effect=shorten)
    monkeypatch.setattr(wire, "request_bytes", wrapped)
    with pytest.raises(Unsettled):
        pair.read(client)
    wrapped.assert_called_once()
    send.assert_not_called()
    assert client.closed


@pytest.mark.parametrize(
    "fault",
    [
        "withdraw",
        "revoked",
        "backwards",
        "timeout",
        "earlier",
        "reply",
        "future",
        "oversize",
        "lost",
        "reentrant",
    ],
)
def test_bad_or_late_reply_stops_without_retry(pair: Pair, fault: str) -> None:
    def send(origin: str, packet: bytes, check: local.Remaining) -> bytes:
        if fault == "future":
            pair.proofs[2] = replace(pair.proofs[2], witnessed=pair.now())
        data = pair.exchange(origin, packet, check)
        if fault == "withdraw":
            pair.stopped.set_result(None)
        elif fault == "revoked":
            pair.live = False
        elif fault == "backwards":
            pair.batch.rig.at -= timedelta(microseconds=1)
        elif fault == "timeout":
            pair.batch.rig.at += timedelta(seconds=8)
        elif fault == "earlier":
            pair.limit = pair.now() + timedelta(seconds=2)
        elif fault == "reply":
            return data.replace(b'"', b'"0', 1)
        elif fault == "oversize":
            return b" " * 2049
        elif fault == "lost":
            raise TimeoutError("synthetic private reply")
        elif fault == "reentrant":
            with pytest.raises(Unsettled):
                pair.read(client)
        return data

    client = pair.start(send)
    with pytest.raises(Unsettled) as error:
        pair.read(client)
    assert error.value.__context__ is None
    assert client.closed
    with pytest.raises(Unsettled):
        pair.read(client)
    assert pair.calls == [2]


def test_concurrent_use_cannot_release_late_reply(pair: Pair) -> None:
    entered, release = Event(), Event()

    def block(origin: str, data: bytes, remaining: local.Remaining) -> bytes:
        result = pair.exchange(origin, data, remaining)
        entered.set()
        assert release.wait(5)
        return result

    client = pair.start(block)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(pair.read, client)
        try:
            assert entered.wait(5)
            with pytest.raises(Unsettled):
                pair.read(client)
            assert client.closed
        finally:
            release.set()
        with pytest.raises(Unsettled):
            first.result(timeout=5)
    assert pair.calls == [2]


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "deadline",
        "redirect",
        "mime",
        "cookie",
        "compression",
        "length",
        "truncated",
    ],
)
def test_https_boundary_without_network(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    conn = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", conn)
    link = conn.return_value
    response = link.getresponse.return_value.__enter__.return_value
    response.status = 307 if fault == "redirect" else 200
    client = pair.start(local.post_once)
    if fault == "deadline":
        link.connect.side_effect = lambda: setattr(
            pair.batch.rig, "at", pair.now() + timedelta(seconds=8)
        )

    def request(
        method: str, path: str, *, body: bytes, headers: dict[str, str]
    ) -> None:
        assert (method, path) == ("POST", wire.PATH)
        assert headers["Accept-Encoding"] == "identity"
        assert set(headers) == {
            "Content-Type",
            "Accept",
            "Accept-Encoding",
            "Cache-Control",
            "Connection",
        }
        data = pair.exchange(_ORIGIN, body, lambda: 1.0)
        fields = {"Content-Type": wire.MIME, "Content-Length": str(len(data))}
        if fault == "mime":
            fields["Content-Type"] = "text/plain"
        elif fault == "compression":
            fields["Content-Encoding"] = "gzip"
        elif fault == "cookie":
            fields["Set-Cookie"] = "sentinel"
        elif fault == "length":
            fields["Content-Length"] = "2049"
        response.getheader.side_effect = fields.get
        response.read.return_value = data[:-1] if fault == "truncated" else data

    link.request.side_effect = request
    if fault == "ok":
        assert pair.read(client) == pair.proofs[2]
        assert client.failure is None
    else:
        with pytest.raises(Unsettled):
            pair.read(client)
        assert client.closed
        first = client.failure
        assert first is not None and first.operation == "choice"
        assert first.remaining_ms is not None and 0 <= first.remaining_ms <= 8000
        if fault == "deadline":
            assert first.stage == "before_write" and first.write == "not_started"
            assert first.remaining_ms == 0 and first.status is None
        else:
            expected = {"compression": "encoding", "truncated": "body"}
            assert first.stage == expected.get(fault, "headers")
            assert first.write == "returned" and first.status == response.status
        assert "sentinel" not in repr(first)
    conn.assert_called_once()
    assert conn.call_args.args == ("synthetic.example.org",)
    options = conn.call_args.kwargs
    assert 0 < options["timeout"] <= 8
    assert options["context"].verify_mode == ssl.CERT_REQUIRED
    assert options["context"].check_hostname
    link.connect.assert_called_once()
    link.close.assert_called_once()
    if fault == "deadline":
        link.request.assert_not_called()
        assert not pair.calls
    else:
        link.request.assert_called_once()
        assert pair.calls == [2]
