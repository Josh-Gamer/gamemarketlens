"""Signed one-shot notices. No production grants, credentials or network."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from test_standing_choice_client import Pair
from test_standing_choice_client import pair as pair

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_choice_ready as ready
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools import standing_choice_client as local


def test_notice_wire() -> None:
    assert ready.READY_CYCLES == tuple(range(31, 40))
    private = Ed25519PrivateKey.generate()
    key = private.public_key()
    at = datetime(2030, 2, 1, tzinfo=UTC)
    end = at + timedelta(seconds=8)
    receipt = "1" * 64
    for sequence, step in enumerate((1, 4), 1):
        body = ready.message(receipt, step, at, end)
        assert body.startswith(ready.PREFIX)
        assert json.loads(body[len(ready.PREFIX) :]) == [
            receipt,
            sequence,
            step,
            at.isoformat(),
            end.isoformat(),
        ]
        frame = private.sign(body) + body
        assert ready.read(frame, key, receipt) == (step, at, end)
        assert ready.acknowledgement(body) != presence.acknowledgement(body)
        with pytest.raises(Unconfirmed):
            ready.read(frame, key, "2" * 64)
        with pytest.raises(Unconfirmed):
            ready.read(frame, Ed25519PrivateKey.generate().public_key(), receipt)
        with pytest.raises(Unconfirmed):
            presence.read(frame, key, receipt)
        for altered in (
            body + b" ",
            body[:-1] + b",0]",
            body.replace(f",{sequence},".encode(), b",3,"),
            body.replace(f",{step},".encode(), b",true,"),
            body.replace(b"+00:00", b"Z"),
            presence.frame(receipt, sequence, at, end),
        ):
            with pytest.raises(Unconfirmed):
                ready.read(private.sign(altered) + altered, key, receipt)
    for bad in (True, 0, 2, 3):
        with pytest.raises(Unconfirmed):
            ready.message(receipt, bad, at, end)
    for cutoff in (at, end + timedelta(microseconds=1)):
        with pytest.raises(Unconfirmed):
            ready.message(receipt, 1, at, cutoff)


def _install(pair: Pair, cycle: int = 31) -> None:
    """Keep the synthetic batch, bind its client to a full stopped prefix."""
    previous = pair.batch.base.opening
    rows = [
        (
            uuid4(),
            previous.model_copy(
                update={
                    "cycle": i,
                    "stopped": True,
                    "approval": sha256(str(i).encode()).hexdigest(),
                }
            ),
        )
        for i in range(2, cycle)
    ]
    binding = replace(
        pair.config.binding,
        cycle=cycle,
        pair_second=rows[0],
        pair_third=rows[1],
        pair_fourth=rows[2],
        pair_fifth=rows[3],
        pair_sixth=rows[4],
        pair_seventh=rows[5],
        pair_eighth=rows[6],
        pair_ninth=rows[7],
        pair_tenth=rows[8],
        pair_tail=tuple(rows[9:-1]),
        pair_previous=rows[-1],
    )
    pair.config = replace(pair.config, binding=binding)


def _receipt(pair: Pair) -> str:
    return wire.boot_receipt(
        pair.config.origin,
        pair.public.public_bytes_raw().hex(),
        wire.commitment(pair.config.binding),
        pair.config.binding.boot,
    )


@pytest.mark.parametrize("cycle", [31, 33, 34, 39])
def test_ready_across_handoff(
    pair: Pair, monkeypatch: pytest.MonkeyPatch, cycle: int
) -> None:
    _install(pair, cycle)
    monkeypatch.setattr(local, "monotonic", lambda: 100.0)
    notices: list[int] = []

    def post(origin: str, frame: bytes, left: local.Remaining) -> bytes:
        assert origin == pair.config.origin and 0 < left() <= 8
        body = frame[64:]
        if body.startswith(presence.PREFIX):
            presence.read(frame, pair.public, receipt)
            return presence.acknowledgement(body)
        if body.startswith(ready.PREFIX):
            step, issued, limit = ready.read(frame, pair.public, receipt)
            assert issued == pair.now() and limit == until
            notices.append(step)
            return ready.acknowledgement(body)
        return pair.exchange(origin, frame, left)

    client = pair.start(post)
    receipt = _receipt(pair)
    signal = client.heartbeat(lambda: True)
    until = pair.now() + timedelta(seconds=4)
    client.notify_ready(receipt, 1, until, lambda: True)
    pair.read(client)
    client.notify_ready(receipt, 4, until, lambda: True)
    assert notices == [1, 4] and pair.calls == [2]
    assert (client._sequence, client._sent) == signal[:2]
    with pytest.raises(Unsettled):
        client.notify_ready(receipt, 4, until, lambda: True)
    assert notices == [1, 4] and client.closed


@pytest.mark.parametrize(
    "fault",
    [
        "lease",
        "cycle",
        "receipt",
        "order",
        "before",
        "revoked",
        "stopped",
        "deadline",
        "lost",
        "wrong_ack",
    ],
)
def test_fail_closed(pair: Pair, monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    _install(pair, 30 if fault == "cycle" else 31)
    clock = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: clock[0])
    calls: list[int] = []

    def post(origin: str, frame: bytes, left: local.Remaining) -> bytes:
        body = frame[64:]
        if body.startswith(presence.PREFIX):
            return presence.acknowledgement(body)
        calls.append(ready.read(frame, pair.public, _receipt(pair))[0])
        if fault == "lost":
            raise TimeoutError("synthetic")
        if fault == "wrong_ack":
            return presence.acknowledgement(body)
        if fault == "stopped":
            pair.stopped.set_result(None)
        if fault == "deadline":
            clock[0] += 2
        return ready.acknowledgement(body)

    client = pair.start(post)
    receipt = _receipt(pair)
    if fault != "lease":
        client.heartbeat(lambda: True)

    def live() -> bool:
        return fault != "before" and not (fault == "revoked" and calls)

    with pytest.raises(Unsettled) as caught:
        client.notify_ready(
            "0" * 64 if fault == "receipt" else receipt,
            4 if fault == "order" else 1,
            pair.now() + timedelta(seconds=2),
            live,
        )
    first = client.failure
    assert first and first.operation == "ready" and client.closed
    assert caught.value.__context__ is None
    with pytest.raises(Unsettled):
        client.notify_ready(receipt, 1, pair.limit, lambda: True)
    assert client.failure is first
    if fault in ("revoked", "stopped", "lost", "wrong_ack", "deadline"):
        assert calls == [1]
    else:
        assert not calls


def test_notice_during_unconfirmed_renewal(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install(pair, 32)
    clock = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: clock[0])
    waiting, finish = Event(), Event()
    observed: list[datetime] = []

    def post(origin: str, frame: bytes, left: local.Remaining) -> bytes:
        body = frame[64:]
        if body.startswith(presence.PREFIX):
            if presence.read(frame, pair.public, receipt)[0] == 2:
                waiting.set()
                assert finish.wait(timeout=5)
            return presence.acknowledgement(body)
        observed.append(ready.read(frame, pair.public, receipt)[2])
        return ready.acknowledgement(body)

    client = pair.start(post)
    receipt = _receipt(pair)
    _, _, first = client.heartbeat(lambda: True)
    clock[0] += 21
    pair.batch.rig.at += timedelta(seconds=21)
    with ThreadPoolExecutor(max_workers=1) as pool:
        heartbeat = pool.submit(client.heartbeat, lambda: True)
        try:
            assert waiting.wait(timeout=5)
            client.notify_ready(receipt, 1, pair.limit, lambda: True)
            assert observed == [first]
        finally:
            finish.set()
        assert heartbeat.result()[0] == 2


@pytest.mark.parametrize(
    ("grant", "dial_us", "cut_us"),
    [
        (None, 7_000_000, 12_000_000),
        (16, 7_000_000, 15_000_000),
        (16, 10_350_302, 16_000_000),
    ],
)
def test_sign_after_connect(
    pair: Pair,
    monkeypatch: pytest.MonkeyPatch,
    grant: int | None,
    dial_us: int,
    cut_us: int,
) -> None:
    _install(pair)
    pair.config = replace(
        pair.config, request_timeout_seconds=12, ready_timeout_seconds=grant
    )
    assert pair.config.request_seconds == pair.config.presence_seconds == 12
    assert pair.config.ready_seconds == (grant or 12)
    clock = [100.0]
    monkeypatch.setattr(local, "monotonic", lambda: clock[0])
    connection = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", connection)
    link = connection.return_value
    response = link.getresponse.return_value.__enter__.return_value
    response.status = 200
    headers = {"Content-Type": wire.MIME, "Content-Length": "32"}
    response.getheader.side_effect = headers.get
    client = pair.start(local.post_once)
    receipt = _receipt(pair)

    def respond(length: int) -> bytes:
        body = link.request.call_args.kwargs["body"][64:]
        if body.startswith(presence.PREFIX):
            return presence.acknowledgement(body)
        return ready.acknowledgement(body)

    response.read.side_effect = respond
    client.heartbeat(lambda: True)

    def connect() -> None:
        pair.batch.rig.at += timedelta(microseconds=dial_us)
        clock[0] += dial_us / 1_000_000

    link.connect.side_effect = connect
    start = pair.now()
    end, cutoff = client.notify_ready(receipt, 1, pair.limit, lambda: True)
    assert end == pytest.approx(100 + cut_us / 1_000_000, rel=0, abs=0.000002)
    assert link.request.call_count == 2
    assert link.request.call_args.args == ("POST", wire.PATH)
    step, issued, until = ready.read(
        link.request.call_args.kwargs["body"], pair.public, receipt
    )
    assert step == 1 and issued == start + timedelta(microseconds=dial_us)
    assert cutoff == until <= issued + timedelta(seconds=8)
    # A fractional monotonic sample can tighten, never extend, by one us.
    assert (
        timedelta()
        <= start + timedelta(microseconds=cut_us) - until
        <= timedelta(microseconds=1)
    )


@pytest.mark.parametrize(("cycle", "grant"), [(30, 16), (31, 17), (31, 7)])
def test_ready_grant_required(pair: Pair, cycle: int, grant: int) -> None:
    _install(pair, cycle)
    pair.config = replace(pair.config, ready_timeout_seconds=grant)
    with pytest.raises(Unsettled):
        pair.start(local.post_once)
