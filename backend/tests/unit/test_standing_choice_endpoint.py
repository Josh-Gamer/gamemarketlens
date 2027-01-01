"""Only the reviewed receiver can take each committed selection."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event, Lock
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.applications import Starlette
from test_standing_choice_client import Pair

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api import render_entry
from game_market_intel.api.bff_choice_endpoint import ChoiceEndpoint, Receiver
from game_market_intel.api.bff_standing_handoff import ServiceRound
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools import standing_choice_client as local

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path


class Channel:
    tick: Callable[[], float]

    def __init__(self, pair: Pair, *, qualification: bool = False) -> None:
        cfg = pair.config
        plan = cfg.binding
        self.pair = pair
        self.ready = True
        self.current = True
        self.delivered: list[int] = []
        self.signals: list[bytes] = []
        self.login = uuid4()
        self.client = pair.start(self.exchange)
        self.server = Receiver(
            cfg.origin,
            self.client.public_bytes_raw().hex(),
            wire.commitment(plan),
            now=pair.now,
        )
        self.scope = ServiceRound(
            plan.window,
            plan.trial,
            plan.build,
            owner_pin(plan.build, plan.trial, plan.owner),
            plan.boot,
            qualification=qualification,
        )
        self.relay = self.server.bind(self.scope, lambda: self.current)
        self.app = render_entry.RenderFreeIngress(
            ChoiceEndpoint(Starlette(), receiver=self.server, ready=lambda: self.ready),
            host=cfg.origin.removeprefix("https://"),
        )

    def post(
        self, body: bytes, headers: dict[str, str] | None = None, path: str = wire.PATH
    ) -> httpx.Response:
        async def run() -> httpx.Response:
            async with httpx.AsyncClient(
                base_url=self.pair.config.origin.replace("https://", "http://"),
                transport=httpx.ASGITransport(app=self.app),
            ) as client:
                return await client.post(
                    path,
                    content=body,
                    headers={
                        "content-type": wire.MIME,
                        "accept": wire.MIME,
                        "accept-encoding": "identity",
                        **(headers or {}),
                    },
                )

        return asyncio.run(run())

    def exchange(self, origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert origin == self.pair.config.origin and remaining() > 0
        response = self.post(body)
        if body[64:].startswith(presence.PREFIX):
            assert response.status_code == 200
            self.signals.append(body)
            return response.content
        self.delivered.append(response.status_code)
        assert response.headers["cache-control"] == "no-store"
        assert "set-cookie" not in response.headers
        if response.status_code != 200:
            assert not response.content
            raise Unsettled()
        assert response.headers["content-type"] == wire.MIME
        duplicate = self.post(body)
        assert duplicate.status_code == 404 and not duplicate.content
        return response.content

    def confirmed_selection(self, position: int, *, notify: bool = True) -> None:
        pair, relay = self.pair, self.relay
        pair.position = position
        before = pair.now()
        pair.batch.restart(position)
        until = pair.now()
        pair.batch.rig.at = before
        while pair.now() + timedelta(seconds=12) < until:
            pair.batch.rig.at += timedelta(seconds=12)
            self.client.heartbeat(lambda: True)
        pair.batch.rig.at = until
        choice = pair.proofs[position]
        name, profile = pair.batch.tasks[position - 2 : position]
        w, session = self.scope.window, self.login
        key, rows = choice.challenge, choice.pairs
        relay.admit_name(w, session, position - 1)
        relay.present(w, session, position - 1, key, rows, name.deadline)
        relay.confirmed(w, session, key, pin(["gml-client-name-v1", key, rows]))
        relay.select(
            w,
            session,
            choice.parent,
            choice.game,
            (key, choice.candidate),
            choice.witnessed,
            profile.deadline,
        )
        if notify:
            relay.committed(position, choice.parent)

    def acknowledge(self, position: int) -> None:
        parent = self.pair.proofs[position].parent
        deadline = self.pair.batch.tasks[position - 1].deadline
        key, expected = "0" + "b" * 63, pin("profile")
        w = self.scope.window
        self.relay.profile_presented(
            w, self.login, position, parent, key, expected, deadline
        )
        assert not self.relay.confirming(w, self.login, key, expected)


@pytest.fixture
def channel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[Channel]:
    monkeypatch.setattr(local, "_PROCESS_SLOT", Lock())
    pair = Pair(tmp_path)
    if hasattr(request, "param"):
        params = request.param
        if not isinstance(params, tuple):
            params = (params, None)
        choice, signal, recover = (*params, False) if len(params) == 2 else params
        pair.config = replace(
            pair.config,
            request_timeout_seconds=choice,
            presence_timeout_seconds=signal,
            recover_presence=recover,
        )
    initial = pair.now()

    def clock() -> float:
        return 100.0 + (pair.now() - initial).total_seconds()

    monkeypatch.setattr(local, "monotonic", clock)
    monkeypatch.setattr(presence, "monotonic", clock)
    instance = Channel(pair)
    instance.tick = clock
    try:
        instance.client.heartbeat(lambda: True)
        yield instance
    finally:
        instance.server.close()
        instance.pair.stopped.set_result(None)
        instance.pair.batch.rig.clean()


_START = datetime(2026, 4, 7, tzinfo=UTC)
_SECOND = timedelta(seconds=1)


@pytest.mark.parametrize("offset", [9, 10, 24, 25, 26])
def test_no_resurrection(offset: int) -> None:
    now = _START
    released = Event()
    lease = presence.Presence(now, now + 120 * _SECOND, lambda: now, released.set)
    try:
        assert not lease.active()
        lease.accept(1, now, now + presence.LIFE)
        now += offset * _SECOND
        for wrong in (1, 3):
            with pytest.raises(Unconfirmed):
                lease.accept(wrong, now, now + presence.LIFE)
        if 10 <= offset < 25:
            lease.accept(2, now, now + presence.LIFE)
            now += 20 * _SECOND
            assert lease.active()
        else:
            with pytest.raises(Unconfirmed):
                lease.accept(2, now, now + presence.LIFE)
            assert lease.active() == (offset < 25)
    finally:
        lease.close()
    assert not lease.active()


def test_deadline_cannot_be_relaxed() -> None:
    now = _START
    lease = presence.Presence(now, now + 120 * _SECOND, lambda: now, Event().set)
    try:
        lease.accept(1, now, now + 17 * _SECOND)
        now += 10 * _SECOND
        with pytest.raises(Unconfirmed):
            lease.accept(2, now, now + presence.LIFE)
        now += 7 * _SECOND
        assert not lease.active()
    finally:
        lease.close()


@pytest.mark.parametrize("timer_first", [False, True])
def test_first_close_survives_cleanup_and_late_timers(
    channel: Channel, caplog: pytest.LogCaptureFixture, timer_first: bool
) -> None:
    lease = channel.server._presence
    assert lease is not None
    assert channel.relay.waiting_allowed()
    channel.pair.batch.rig.at += presence.LIFE
    # The lease itself expires even before its timer callback has run.
    assert not channel.relay.waiting_allowed()
    if timer_first:
        lease._expire(1)
    channel.server.close()
    lease._expire(1)
    assert lease.expired is timer_first and channel.relay.closed
    assert not channel.relay.waiting_allowed()
    reply = channel.post(channel.signals[0])
    assert reply.status_code == 404 and reply.content == b""
    reason = "timer_expired" if timer_first else "receiver"
    assert f"stage=presence rule={reason} started=False" in caplog.text


def test_timer_during_receiver_check(
    channel: Channel, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    lease = channel.server._presence
    assert lease is not None

    def active() -> bool:
        channel.pair.batch.rig.at += presence.LIFE
        lease._expire(1)
        return True

    monkeypatch.setattr(channel.server, "_current", active)
    assert channel.post(channel.signals[0]).status_code == 404
    assert channel.relay.closed and not channel.delivered
    assert caplog.messages == [
        "choice_rejected stage=presence rule=timer_expired started=False"
    ]


def test_idle_server_removes_pending_without_request(channel: Channel) -> None:
    pair = channel.pair
    key = Ed25519PrivateKey.generate()
    server = Receiver(
        pair.config.origin,
        key.public_key().public_bytes_raw().hex(),
        wire.commitment(pair.config.binding),
        now=pair.now,
    )
    relay = server.bind(channel.scope, lambda: True)
    fired = Event()
    original = channel.server
    channel.server = server
    try:
        server._stop.add_done_callback(lambda _: fired.set())
        channel.app = render_entry.RenderFreeIngress(
            ChoiceEndpoint(Starlette(), receiver=server, ready=lambda: True),
            host=pair.config.origin.removeprefix("https://"),
        )
        start = pair.now()
        message = presence.frame(
            server.receipt(), 1, start, start + timedelta(milliseconds=600)
        )
        body = key.sign(message) + message
        assert channel.post(body).content == presence.acknowledgement(message)
        first = pair.proofs[2]
        relay.present(
            channel.scope.window,
            channel.login,
            1,
            first.challenge,
            first.pairs,
            pair.batch.tasks[0].deadline,
        )
        assert not relay.closed
        assert fired.wait(3)
        assert relay.closed and relay._list is None and relay._event is None
        assert channel.post(body).status_code == 404
    finally:
        server.close()
        channel.server = original


def test_replayed_or_other_identity_never_extends(channel: Channel) -> None:
    pair = channel.pair
    (first,) = channel.signals
    assert channel.post(first).status_code == 404
    other = Ed25519PrivateKey.generate()
    pair.batch.rig.at += presence.PERIOD
    now = pair.now()
    text = presence.frame(channel.server.receipt(), 2, now, now + presence.LIFE)
    assert channel.post(other.sign(text) + text).status_code == 404
    assert channel.client.heartbeat(lambda: True) == (2, now, now + presence.LIFE)
    with pytest.raises(Unsettled):
        channel.client.heartbeat(lambda: True)
    assert len(channel.signals) == 2 and channel.client.closed


@pytest.mark.parametrize("preference", ["br, gzip", "gzip, br"])
def test_edge_preferences_do_not_change_the_signed_body(
    channel: Channel, preference: str
) -> None:
    post = channel.post

    def via_edge(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        assert origin == channel.pair.config.origin and remaining() > 0
        headers = {"accept-encoding": preference}
        for invalid in (
            {"content-encoding": "br"},
            {"accept-encoding": "identity;q=0"},
            {"cookie": "synthetic=example"},
        ):
            response = post(body, {**headers, **invalid})
            assert response.status_code == 404 and not response.content
        response = post(body, headers)
        assert response.status_code == 200
        assert "content-encoding" not in response.headers
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["content-length"] == str(len(response.content))
        assert post(body, headers).status_code == 404
        return response.content

    pair = channel.pair
    channel.client._transport = via_edge
    channel.confirmed_selection(2)
    assert pair.read(channel.client) == pair.proofs[2]
    channel.acknowledge(2)
    pair.batch.rig.at += presence.PERIOD
    assert channel.client.heartbeat(lambda: True)[0] == 2


@pytest.mark.parametrize(
    ("channel", "loss", "lookup_status", "recovered"),
    [
        ((12, 16, True), "lost_headers", 200, True),
        ((12, 16, True), "empty_body", 200, True),
        ((12, 16, True), "soft_timeout", 200, True),
        ((12, 16, True), "no_budget", None, False),
        ((12, 16, True), "before_lookup", None, False),
        ((12, 16, True), "never_received", 404, False),
        ((12, 16, True), "lost_lookup", 200, False),
        ((12, 16, True), "lookup_connect", None, False),
        ((12, 16, True), "lookup_utc", None, False),
        ((12, 16, True), "other_ack", 200, False),
        ((12, 16, True), "wrong_signer", 404, False),
        ((12, 16, True), "server_revoked", 404, False),
        ((12, 16, True), "client_revoked", None, False),
        ((12, 16, True), "signed_expiry", 200, False),
        ((12, 16, True), "prior_expiry", 200, False),
        ((12, 16, True), "partial_body", None, False),
        ((12, 16, True), "partial_body_cleanup", None, False),
        ((12, 16, True), "bad_length_cleanup", None, False),
        ((12, 16, True), "invalid_headers", None, False),
        ((12, 16), "lost_headers", None, False),
        ((12, 16), "empty_body", None, False),
        (12, "lost_headers", None, False),
        (12, "empty_body", None, False),
    ],
    indirect=["channel"],
)
def test_lost_presence_acknowledgement_is_read_once(
    channel: Channel,
    monkeypatch: pytest.MonkeyPatch,
    loss: str,
    lookup_status: int | None,
    recovered: bool,
) -> None:
    from http.client import RemoteDisconnected

    pair, client = channel.pair, channel.client
    lease = channel.server._presence
    assert lease is not None
    previous = lease._until
    pair.batch.rig.at += timedelta(seconds=client.next_signal_delay())
    metrics = Mock()
    monkeypatch.setattr(client, "_timing", metrics)
    monkeypatch.setattr(client, "_transport", local.post_once)
    links: list[MagicMock] = []
    writes: list[bytes] = []
    replies: list[httpx.Response] = []
    snapshots: list[tuple[int, datetime, datetime, float, object]] = []

    def advance(seconds: float) -> None:
        pair.batch.rig.at += timedelta(seconds=seconds)

    def connection(*args: object, **kwargs: object) -> MagicMock:
        link = MagicMock()
        links.append(link)
        if len(links) == 1 and loss == "prior_expiry":
            link.connect.side_effect = lambda: advance(9)
        elif len(links) == 2 and loss == "lookup_connect":
            link.connect.side_effect = TimeoutError()
        elif len(links) == 2 and loss == "lookup_utc":
            tick = channel.tick()
            monkeypatch.setattr(local, "monotonic", lambda: tick)
            link.connect.side_effect = lambda: advance(8)
        else:
            link.connect.side_effect = lambda: advance(0.25)

        def dispatch(*args: object, body: bytes, **kwargs: object) -> None:
            writes.append(body)
            original = len(writes) == 1
            if original and loss == "never_received":
                link.getresponse.side_effect = RemoteDisconnected("")
                return
            sent = body
            if not original and loss == "server_revoked":
                channel.current = False
            if not original and loss == "wrong_signer":
                key = Ed25519PrivateKey.generate()
                sent = key.sign(body[64:]) + body[64:]
            result = channel.post(sent)
            replies.append(result)
            snapshots.append(
                (lease._number, lease._issued, lease._until, lease._stop, lease._timer)
            )
            response = link.getresponse.return_value.__enter__.return_value
            response.status = result.status_code
            response.getheader.side_effect = result.headers.get
            response.read.return_value = result.content
            if original:
                advance(0.25)
                if loss == "soft_timeout":

                    def wait_for_headers() -> None:
                        timeout = link.sock.settimeout.call_args.args[0]
                        assert timeout == pytest.approx(3.875)
                        advance(timeout)
                        raise TimeoutError()

                    link.getresponse.side_effect = wait_for_headers
                elif loss == "before_lookup":

                    def expired_before_lookup() -> None:
                        advance(7.75)
                        raise TimeoutError()

                    link.getresponse.side_effect = expired_before_lookup
                elif loss == "no_budget":
                    advance(7.75)
                    link.getresponse.side_effect = TimeoutError()
                elif loss == "empty_body":
                    response.read.return_value = b""
                elif loss in ("partial_body", "partial_body_cleanup"):
                    response.read.return_value = result.content[:1]
                    if loss == "partial_body_cleanup":
                        cleanup = link.getresponse.return_value.__exit__
                        cleanup.side_effect = TimeoutError()
                elif loss == "bad_length_cleanup":
                    headers = dict(result.headers)
                    headers["content-length"] = "31"
                    response.getheader.side_effect = httpx.Headers(headers).get
                    cleanup = link.getresponse.return_value.__exit__
                    cleanup.side_effect = ConnectionResetError()
                elif loss == "invalid_headers":
                    response.getheader.side_effect = {"Content-Length": "32"}.get
                    response.read.return_value = b""
                else:
                    if loss == "client_revoked":
                        pair.live = False
                    link.getresponse.side_effect = RemoteDisconnected("")
            elif loss == "lost_lookup":
                link.getresponse.side_effect = RemoteDisconnected("")
            elif loss == "other_ack":
                response.read.return_value = presence.acknowledgement(
                    channel.signals[0][64:]
                )
            elif loss == "signed_expiry":
                pair.batch.rig.at = lease._issued + timedelta(seconds=8)
            elif loss == "prior_expiry":
                pair.batch.rig.at = previous

        link.request.side_effect = dispatch
        return link

    monkeypatch.setattr(local, "HTTPSConnection", connection)
    monkeypatch.setattr(local, "sleep", advance)
    if recovered:
        signal = client.heartbeat(lambda: True)
        assert client.failure is None and not client.closed
        assert signal == (2, lease._issued, lease._until)
        assert lease._until == lease._issued + timedelta(seconds=25)
        assert snapshots[0] == snapshots[1]
        assert client._sent == lease._issued
        delay = 6.125 if loss == "soft_timeout" else 10.0
        assert client.next_signal_delay() == pytest.approx(delay)
        assert replies[1].content == presence.acknowledgement(writes[0][64:])
        duplicate = channel.post(writes[1])
        assert duplicate.status_code == 404 and not duplicate.content
        assert lease._number == 2 and lease._until == signal[2]
    else:
        with pytest.raises(Unsettled):
            client.heartbeat(lambda: True)
        first = client.failure
        assert first is not None and client.closed
        if loss in ("partial_body_cleanup", "bad_length_cleanup"):
            assert (first.stage, first.reason) == ("body", "unsettled")
        if loss in ("lookup_connect", "lookup_utc"):
            assert len(links) == 2
        if len(links) == 2:
            assert first.stage == "response" and first.reason == "io"
            detail = first.lookup
            assert detail is not None and detail.operation == "receipt"
            assert detail.sequence == first.sequence == 2
            assert detail.elapsed_us is not None and detail.remaining_us is not None
            assert detail.lookup is None
            if loss == "lookup_connect":
                assert (detail.stage, detail.reason) == ("connect", "timeout")
                assert detail.write == "not_started" and detail.remaining_us > 0
            elif loss == "lookup_utc":
                assert detail.stage == "before_write" and detail.write == "not_started"
                assert detail.boundary == "deadline" and detail.remaining_us < 0
            elif loss == "lost_lookup":
                assert (detail.stage, detail.reason) == ("response", "io")
            elif loss == "other_ack":
                assert (detail.stage, detail.reason) == ("acknowledgement", "unsettled")
            elif loss in ("prior_expiry", "signed_expiry"):
                assert detail.boundary in ("prior_lease", "deadline")
                assert detail.remaining_us <= 0
            else:
                assert (detail.stage, detail.status) == ("headers", 404)
        elif loss == "before_lookup":
            assert len(links) == 1 and first.reason == "timeout"
            assert first.stage == "response" and first.write == "returned"
            detail = first.lookup
            assert detail is not None and detail.operation == "receipt"
            assert detail.stage == "before_lookup" and detail.write == "not_started"
            assert detail.sequence == first.sequence == 2 and detail.status is None
            assert detail.boundary == "deadline" and detail.remaining_us == 0
        else:
            assert first.lookup is None
        with pytest.raises(Unsettled):
            client.heartbeat(lambda: True)
        assert client.failure is first
    assert len(writes) == 1 + int(lookup_status is not None)
    assert writes[0][64:].startswith(presence.PREFIX)
    if lookup_status is not None:
        assert writes[1][64:].startswith(presence.LOOKUP)
        assert replies[-1].status_code == lookup_status
        pair.public.verify(writes[1][:64], writes[1][64:])
    if loss == "never_received":
        assert len(replies) == 1 and lease._number <= 1
    else:
        assert replies[0].status_code == 200 and len(replies[0].content) == 32
    assert not channel.delivered
    for link in links:
        link.close.assert_called_once()
    successes = [
        event.args[1:5]
        for event in metrics.call_args_list
        if event.args[3] == "accepted_recovered"
    ]
    expected = [("presence", 2, "accepted_recovered", 200)] if recovered else []
    assert successes == expected


@pytest.mark.parametrize("stop", ["expired", "revoked"])
def test_receipt_stops_after_headers(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    from starlette.types import Message

    lease = channel.server._presence
    key = channel.client._key
    assert lease is not None and key is not None
    message = presence.lookup(channel.signals[0][64:])
    body = key.sign(message) + message
    sent: list[str] = []

    async def send(event: Message) -> None:
        sent.append(str(event["type"]))
        if stop == "revoked":
            channel.current = False
        else:
            # The server UTC clock has not advanced, but its monotonic
            # readback deadline has elapsed while sending the headers.
            monkeypatch.setattr(presence, "monotonic", lambda: lease._confirm_stop)

    with pytest.raises(Unconfirmed):
        asyncio.run(channel.server.respond(body, send))
    assert sent == ["http.response.start"]
    channel.current = True
    assert channel.post(body).status_code == 404


@pytest.mark.parametrize("channel", [None, 12, (12, 16, True)], indirect=True)
def test_consecutive_slow_and_fast_writes_keep_minimum_spacing(
    channel: Channel, monkeypatch: pytest.MonkeyPatch
) -> None:
    pair = channel.pair
    conn = Mock()
    link = conn.return_value
    response = Mock(status=200)
    link.getresponse.return_value = MagicMock()
    link.getresponse.return_value.__enter__.return_value = response
    writes: list[datetime] = []

    def advance(seconds: float) -> None:
        pair.batch.rig.at += timedelta(seconds=seconds)

    def dispatch(
        method: str, path: str, *, body: bytes, headers: dict[str, str]
    ) -> None:
        assert method == "POST" and path == wire.PATH
        writes.append(pair.now())
        reply = channel.post(body)
        assert reply.status_code == 200
        response.getheader.side_effect = reply.headers.get
        response.read.return_value = reply.content

    slow = 8.008890 if pair.config.request_seconds == 12 else 7.5
    if pair.config.recover_presence:
        slow = 10.350302
    link.connect.side_effect = lambda: advance(slow if len(writes) % 2 == 0 else 0.0)
    link.request.side_effect = dispatch
    monkeypatch.setattr(local, "HTTPSConnection", conn)
    monkeypatch.setattr(local, "sleep", advance)
    monkeypatch.setattr(channel.client, "_transport", local.post_once)
    for n in (2, 3, 4):
        advance(channel.client.next_signal_delay())
        assert channel.client.heartbeat(lambda: True)[0] == n
    assert writes[1] - writes[0] >= presence.PERIOD
    assert writes[2] - writes[1] >= presence.PERIOD
    assert link.close.call_count == len(writes) == 3


@pytest.mark.parametrize(
    ("channel", "connect_us", "flight_us", "server_skew_us", "outcome"),
    [
        (None, 6_262_644, 926_613, 1_000_000, "ok"),
        (None, 6_262_644, 926_613, -500_000, "ok"),
        (None, 6_262_644, 926_613, -926_614, "window"),
        (None, 100_000, 6_999_999, 1_000_000, "ok"),
        (None, 100_000, 7_000_000, 1_000_000, "age"),
        (None, 7_999_999, 1, 0, "late"),
        (None, 8_000_000, 0, 0, "no_write"),
        (None, 6_262_644, 0, 0, "revoked"),
        (12, 8_008_890, 500_000, 0, "ok"),
        (12, 11_999_999, 1, 0, "late"),
        (12, 12_000_000, 0, 0, "no_write"),
        (12, 8_008_890, 0, 0, "revoked"),
        (12, 100_000, 7_000_000, 1_000_000, "age"),
        # Slow preparation leaves 184409 us to receive a reply at the old cap.
        (12, 11_815_591, 184_409, 0, "late"),
        ((12, 16), 11_815_591, 882_701, 1_000_000, "ok"),
        ((12, 16), 11_815_591, 0, 0, "revoked"),
        ((12, 16), 100_000, 7_000_000, 1_000_000, "age"),
        # The previous 25-second lease still expires 14.5 s into this renewal.
        ((12, 16), 14_500_000, 0, 0, "no_write"),
    ],
    indirect=["channel"],
)
def test_age_at_verified_write(
    channel: Channel,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    connect_us: int,
    flight_us: int,
    server_skew_us: int,
    outcome: str,
) -> None:
    pair, client, receiver = channel.pair, channel.client, channel.server
    lease = receiver._presence
    assert lease is not None
    pair.batch.rig.at += timedelta(seconds=client.next_signal_delay())
    # Client UTC and monotonic advance with the rig. The independent peer
    # starts at a different UTC offset, with an unrelated monotonic epoch.
    remote = pair.now() + timedelta(microseconds=server_skew_us)
    peer_ticks = 3000.0
    lease._stop = peer_ticks + (lease._until - pair.now()).total_seconds()
    monkeypatch.setattr(presence, "monotonic", lambda: peer_ticks)
    monkeypatch.setattr(receiver, "_now", lambda: remote)
    monkeypatch.setattr(lease, "_now", lambda: remote)
    import logging

    clock_log = logging.getLogger("uvicorn.error.gml_choice_clock")
    # Uvicorn may already have disabled propagation to pytest's root handler.
    monkeypatch.setattr(clock_log, "handlers", [caplog.handler])
    monkeypatch.setattr(clock_log, "propagate", False)
    caplog.set_level(logging.INFO, logger=clock_log.name)
    metrics = Mock()
    monkeypatch.setattr(client, "_timing", metrics)
    link = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", Mock(return_value=link))
    monkeypatch.setattr(client, "_transport", local.post_once)
    reply = link.getresponse.return_value.__enter__.return_value

    def advance(us: int) -> None:
        nonlocal remote, peer_ticks
        pair.batch.rig.at += timedelta(microseconds=us)
        remote += timedelta(microseconds=us)
        peer_ticks += us / 1_000_000

    def connect() -> None:
        advance(connect_us)
        if outcome == "revoked":
            pair.live = False

    def dispatch(*args: object, body: bytes, **kwargs: object) -> None:
        seq, stamp, _ = presence.read(body, pair.public, receiver.receipt())
        assert seq == 2 and stamp == pair.now()
        advance(flight_us)
        result = channel.post(body)
        reply.status = result.status_code
        reply.getheader.side_effect = result.headers.get
        reply.read.return_value = result.content

    link.connect.side_effect = connect
    link.request.side_effect = dispatch
    if outcome == "ok":
        assert client.heartbeat(lambda: True)[0] == 2
        assert client.failure is None
    else:
        with pytest.raises(Unsettled):
            client.heartbeat(lambda: True)
        assert client.closed and client.failure is not None
    metrics.assert_called_once()
    cycle, op, seq, stage, status, marks, sign = metrics.call_args.args
    assert (cycle, op, seq) == (pair.config.binding.cycle, "presence", 2)
    assert marks[2] == connect_us
    if outcome in ("no_write", "revoked"):
        assert status is None and sign is None
        link.request.assert_not_called()
    else:
        assert sign == connect_us
        assert (stage == "accepted") == (outcome == "ok")
        if outcome == "late":
            assert reply.status == 200 and status is None
            assert stage == "response" and client.failure is not None
            assert client.failure.remaining_us == 0
            link.getresponse.assert_not_called()
        else:
            assert status == (200 if outcome == "ok" else 404)
        assert any(
            f"ordinal=2 age_us={flight_us + server_skew_us} " in line
            for line in caplog.messages
        )
        if status == 404:
            assert any(f"rule={outcome} " in line for line in caplog.messages)
        link.request.assert_called_once()
    link.close.assert_called_once()


@pytest.mark.parametrize("channel", [None, 12, (12, 16)], indirect=True)
@pytest.mark.parametrize("skew_us", [-250_000, 250_000])
def test_original_choice_witness_precedes_late_signature(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, skew_us: int
) -> None:
    pair = channel.pair
    client = channel.client
    calls: list[int] = []
    link = MagicMock()
    monkeypatch.setattr(local, "HTTPSConnection", Mock(return_value=link))
    reply = link.getresponse.return_value.__enter__.return_value

    def dispatch(*args: object, body: bytes, **kwargs: object) -> None:
        n, _, _, issued, cutoff = wire.verify_request(
            body, pair.public, wire.commitment(pair.config.binding), pair.config.origin
        )
        assert pair.proofs[n].witnessed < issued == pair.now()
        expected = 2 if pair.config.request_seconds == 8 else (8 if n == 2 else 3)
        assert cutoff - issued == timedelta(seconds=expected)
        calls.append(n)
        pair.batch.rig.at += timedelta(milliseconds=500)
        result = channel.post(body)
        reply.status = result.status_code
        reply.getheader.side_effect = result.headers.get
        reply.read.return_value = result.content

    def connect() -> None:
        delay = 6 if pair.config.request_seconds == 8 else (1 if not calls else 9)
        pair.batch.rig.at += timedelta(seconds=delay)

    link.connect.side_effect = connect
    link.request.side_effect = dispatch
    for number in (2, 4):
        channel.confirmed_selection(number)
        with monkeypatch.context() as patch:
            patch.setattr(client, "_transport", local.post_once)
            patch.setattr(
                channel.server,
                "_now",
                lambda: pair.now() + timedelta(microseconds=skew_us),
            )
            assert pair.read(client) == pair.proofs[number]
        channel.acknowledge(number)
    assert calls == [2, 4] and link.close.call_count == 2


def test_lost_clock_sample_never_relabels_the_next_phase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = local._Attempt("presence", "connect", Mock(), origin=100.0)
    samples = Mock(side_effect=[101.0, RuntimeError(), 103.0])
    monkeypatch.setattr(local, "monotonic", samples)
    trace.mark()
    trace.mark()
    trace.mark()
    trace.mark_sign()
    assert trace.milestones == (1_000_000,)
    assert trace.signing_us is None


def test_timer_failure_retires_the_waiting_selection(
    channel: Channel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    channel.confirmed_selection(2)
    assert channel.relay._event is not None
    channel.pair.batch.rig.at += presence.PERIOD
    timer = Mock()
    timer.return_value.start.side_effect = RuntimeError
    monkeypatch.setattr(presence, "Timer", timer)
    with pytest.raises(Unsettled):
        channel.client.heartbeat(lambda: True)
    timer.return_value.start.assert_called_once()
    assert channel.relay.closed and not channel.relay.presence_allowed()
    assert channel.relay._event is None and channel.client.closed


@pytest.mark.parametrize("channel", [None, 12], indirect=True)
@pytest.mark.parametrize("lag", [7.5, 8.0])
def test_renewal_uses_issue_time(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, lag: float
) -> None:
    pair = channel.pair
    issued: list[datetime] = []

    def slow(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        issued.append(pair.now())
        result = channel.exchange(origin, body, remaining)
        pair.batch.rig.at += timedelta(seconds=lag)
        return result

    monkeypatch.setattr(channel.client, "_transport", slow)
    for n in (2, 3, 4):
        wait = channel.client.next_signal_delay()
        assert wait == (10.5 if n == 2 else 3.0)
        pair.batch.rig.at += timedelta(seconds=wait)
        if lag == 8.0:
            with pytest.raises(Unsettled):
                channel.client.heartbeat(lambda: True)
            assert len(issued) == 1 and channel.client.closed
            return
        assert channel.client.heartbeat(lambda: True)[0] == n
    assert issued[-1] - issued[0] == 21 * _SECOND


@pytest.mark.parametrize(
    ("before_issue_us", "after_issue_us", "rule"),
    [
        (0, 7_684_879, None),
        (6_815_120, 7_684_879, None),
        (6_815_121, 7_684_879, "prior_lease"),
        (0, 8_000_000, "age"),
    ],
)
def test_previous_lease_is_separate_from_send_deadline(
    channel: Channel,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    before_issue_us: int,
    after_issue_us: int,
    rule: str | None,
) -> None:
    rig = channel.pair.batch.rig
    rig.at += timedelta(seconds=channel.client.next_signal_delay())
    # Delay the start to exercise the previous lease independently of the
    # request deadline. Time spent inside authorize is covered separately.
    rig.at += timedelta(microseconds=before_issue_us)
    responses: list[int] = []

    def authorize() -> bool:
        return channel.current

    def delayed(origin: str, body: bytes, remaining: local.Remaining) -> bytes:
        rig.at += timedelta(microseconds=after_issue_us)
        response = channel.post(body)
        responses.append(response.status_code)
        if response.status_code != 200:
            assert response.status_code == 404 and not response.content
            raise Unsettled()
        return response.content

    monkeypatch.setattr(channel.client, "_transport", delayed)
    if rule is None:
        assert channel.client.heartbeat(authorize)[0] == 2
        assert responses == [200]
        assert not caplog.messages
    else:
        with pytest.raises(Unsettled):
            channel.client.heartbeat(authorize)
        assert responses == [404]
        assert caplog.messages == [
            f"choice_rejected stage=presence rule={rule} started=False"
        ]
        assert channel.client.closed
    assert not channel.delivered


def test_response_unchanged_when_diagnostic_fails(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import logging

    (first,) = channel.signals
    assert channel.post(first).status_code == 404
    assert caplog.messages == [
        "choice_rejected stage=presence rule=sequence started=False"
    ]
    fail = Mock(side_effect=RuntimeError("private diagnostic detail"))
    logger = logging.getLogger("game_market_intel.api.bff_choice_endpoint")
    monkeypatch.setattr(logger, "warning", fail)
    duplicate = channel.post(first)
    assert duplicate.status_code == 404 and not duplicate.content
    fail.assert_called_once()
    assert "private" not in caplog.text and not channel.delivered
    assert channel.relay.waiting_allowed()  # A rejected duplicate is not a stop.


def test_local_revocation_does_not_send_another_message(channel: Channel) -> None:
    channel.pair.batch.rig.at += presence.PERIOD
    with pytest.raises(Unsettled):
        channel.client.heartbeat(lambda: False)
    assert channel.client.closed and len(channel.signals) == 1


def test_once_for_each_original_ordered_list(channel: Channel) -> None:
    pair = channel.pair
    binding = pair.config.binding
    assert channel.relay.matches(binding.owner, binding.trial, binding.build)
    assert not channel.relay.matches(uuid4(), binding.trial, binding.build)
    with pytest.raises(Unconfirmed):
        channel.server.bind(channel.scope, lambda: True)
    for number in (2, 4):
        channel.confirmed_selection(number)
        assert pair.read(channel.client) == pair.proofs[number]
        channel.acknowledge(number)
    assert channel.delivered == [200, 200]
    assert len(channel.signals) > 50
    # Only the final independent ledger check may outlive proof custody.
    assert channel.relay.closed and channel.relay.presence_allowed()
    assert not channel.relay.waiting_allowed()
    pair.batch.rig.at += presence.PERIOD
    assert channel.client.heartbeat(lambda: True)[0] == len(channel.signals)
    assert channel.delivered == [200, 200] and channel.relay.closed
    channel.relay.close()
    assert not channel.relay.presence_allowed()
    pair.batch.rig.at += presence.PERIOD
    with pytest.raises(Unsettled):
        channel.client.heartbeat(lambda: True)
    channel.client.close()
    assert channel.relay.closed and channel.client.closed


@pytest.mark.parametrize("state", ["ready", "closed", "revoked", "expired", "lost"])
def test_inflight(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    pair, relay = channel.pair, channel.relay
    channel.confirmed_selection(2, notify=False)
    entered = Event()
    initial = relay.take

    def track(*args: object, **kwargs: object) -> object:
        entered.set()
        value: object = original(*args, **kwargs)
        if state == "revoked":
            channel.current = False
        return value

    original = Mock(wraps=initial)
    monkeypatch.setattr(relay, "take", track)
    if state == "lost":

        def drop(origin: str, data: bytes, remaining: local.Remaining) -> bytes:
            channel.exchange(origin, data, remaining)
            raise TimeoutError

        monkeypatch.setattr(channel.client, "_transport", drop)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(pair.read, channel.client)
        assert entered.wait(3) and not first.done()
        if state == "closed":
            channel.server.close()
        else:
            if state == "expired":
                pair.batch.rig.at += timedelta(seconds=8)
            relay.committed(2, pair.proofs[2].parent)
        if state == "ready":
            assert first.result(3) == pair.proofs[2]
            assert channel.delivered == [200]
        else:
            with pytest.raises(Unsettled):
                first.result(3)
            assert channel.client.closed
            with pytest.raises(Unsettled):
                pair.read(channel.client)
            assert channel.delivered == ([200] if state == "lost" else [404])
    assert original.call_count == 1


@pytest.mark.parametrize(
    "reason",
    ["key", "scope", "cookie", "origin", "gzip", "path", "transfer", "ready"],
)
def test_invalid_message_never_claims(
    channel: Channel, monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    pair = channel.pair
    channel.confirmed_selection(2)
    send = channel.exchange

    def post(origin: str, data: bytes, remaining: local.Remaining) -> bytes:
        path = wire.PATH
        headers = {}
        bad = data
        if reason == "key":
            bad = bytes([data[0] ^ 1]) + data[1:]
        if reason == "scope":
            bad = data[:-1]
        if reason == "cookie":
            headers["cookie"] = "synthetic=example"
        if reason == "origin":
            headers["origin"] = origin
        if reason == "gzip":
            headers["content-encoding"] = "gzip"
        if reason == "path":
            path += "?bad=1"
        if reason == "transfer":
            headers["transfer-encoding"] = "chunked"
        channel.ready = reason != "ready"
        rejected = channel.post(bad, headers, path)
        assert rejected.status_code == 404 and not rejected.content
        assert not channel.relay.closed
        channel.ready = True
        return send(origin, data, remaining)

    monkeypatch.setattr(channel.client, "_transport", post)
    assert pair.read(channel.client) == pair.proofs[2]
    assert channel.delivered == [200]
