"""Bounded socket protocol using only synthetic frames."""

from __future__ import annotations

import socket
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from game_market_intel.api import bff_lookup_keeper as keeper
from game_market_intel.api.bff_lookup_exchange import Grant
from game_market_intel.services.experiment_cleanup_agent import Status
from game_market_intel.services.experiment_turn import Unconfirmed


def test_child_inherits_only_the_explicit_socket_descriptor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    launch = Mock()
    wait = launch.return_value.wait
    wait.return_value = 0
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setattr("subprocess.Popen", launch)
    with keeper._child() as (peer, process):
        assert process is launch.return_value
        launch.assert_called_once()
        options = launch.call_args.kwargs
        descriptor = options["stdin"]
        assert type(descriptor) is int and descriptor >= 0
        assert options["close_fds"] is True and options["env"] == {}
        assert peer.fileno() >= 0 and descriptor != peer.fileno()
    wait.assert_called_once_with(timeout=45)
    assert peer.fileno() == -1


def test_child_pins_the_render_root_without_inheriting_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.api.render_entry import CA_BUNDLE

    factory = Mock()
    monkeypatch.setattr(keeper, "create_postgresql_engine", factory)
    monkeypatch.setenv("PGSSLROOTCERT", "untrusted")
    peer, sender = socket.socketpair()
    with peer, sender:
        peer.settimeout(1)
        keeper._send(
            sender,
            b"postgresql+psycopg://fixture@fixture.neon.tech/sample"
            b"?sslmode=verify-full&connect_timeout=6",
        )
        assert keeper._connect(peer) is factory.return_value
    factory.assert_called_once()
    url = factory.call_args.args[0]
    assert url.host == "fixture.neon.tech"
    assert url.query == {
        "sslrootcert": CA_BUNDLE,
        "sslmode": "verify-full",
        "connect_timeout": "6",
    }


@pytest.mark.parametrize(
    "address",
    [
        b"fixture.neon.tech/sample?sslmode=require",
        b"fixture-pooler.neon.tech/sample?sslmode=verify-full",
        b"fixture.invalid/sample?sslmode=verify-full",
        b"fixture.neon.tech/sample?sslmode=verify-full&sslrootcert=untrusted",
    ],
)
def test_child_rejects_wrong_target_or_tls_profile(
    monkeypatch: pytest.MonkeyPatch, address: bytes
) -> None:
    factory = Mock()
    monkeypatch.setattr(keeper, "create_postgresql_engine", factory)
    peer, sender = socket.socketpair()
    with peer, sender:
        peer.settimeout(1)
        keeper._send(sender, b"postgresql+psycopg://fixture@" + address)
        with pytest.raises(Unconfirmed):
            keeper._connect(peer)
    factory.assert_not_called()


def test_peer_requires_seal_then_positive_disposal_once() -> None:
    first, second = socket.socketpair()
    with first, second:
        first.settimeout(1)
        second.settimeout(1)
        control = keeper.Remote(first, Mock())
        grant = Grant(b"synthetic", 123, 432)
        keeper._send(second, b"sealed")
        control.accept(grant)
        assert keeper._read(second)[12:] == grant.value
        with pytest.raises(Unconfirmed):
            control.accept(grant)
        receipt = Status("a" * 64, datetime.now(UTC), "destroyed", "b" * 64, True)
        keeper._send(second, keeper._STATUS.dump_json(receipt))
        assert control.complete() == receipt
        assert keeper._read(second) == b"finish"
        with pytest.raises(Unconfirmed):
            control.complete()
        assert "synthetic" not in repr(control)


@pytest.mark.parametrize("payload", (b"no", b"", b"sealed-twice"))
def test_ambiguous_ack_does_not_let_the_caller_resend(payload: bytes) -> None:
    first, second = socket.socketpair()
    with first, second:
        first.settimeout(1)
        second.settimeout(1)
        control = keeper.Remote(first, Mock())
        value = Grant(b"synthetic", 300, 90)
        if payload:
            keeper._send(second, payload)
        second.shutdown(socket.SHUT_WR)
        for _ in range(2):
            with pytest.raises(Unconfirmed):
                control.accept(value)
        first.shutdown(socket.SHUT_WR)
        assert keeper._read(second)[12:] == value.value
        assert not second.recv(1)


@pytest.mark.parametrize("fault", ["exit", "timeout", "closed", "wrong"])
def test_receiver_must_still_be_ready_at_handoff(fault: str) -> None:
    first, second = socket.socketpair()
    with first, second:
        process = Mock()
        process.poll.return_value = None
        remote = keeper.Remote(first, process)
        assert not remote.ready()
        keeper._send(second, (b"a" if fault != "wrong" else b"b") * 64)
        if fault == "wrong":
            with pytest.raises(Unconfirmed):
                remote.arm("a" * 64)
        else:
            remote.arm("a" * 64)
            assert remote.ready()
        assert keeper._read(second) == b"a" * 64
        if fault == "exit":
            process.poll.return_value = 1
        elif fault == "timeout":
            remote.armed_until = 0
        elif fault == "closed":
            second.close()
        assert not remote.ready()
        with pytest.raises(Unconfirmed):
            remote.arm("a" * 64)


def test_disposal_alone_cannot_authorize_success() -> None:
    first, second = socket.socketpair()
    with first, second:
        first.settimeout(1)
        control = keeper.Remote(first, Mock(), accepted=True)
        status = Status("a" * 64, datetime.now(UTC), "destroyed", None, True)
        keeper._send(second, keeper._STATUS.dump_json(status))
        with pytest.raises(Unconfirmed):
            control.complete()
