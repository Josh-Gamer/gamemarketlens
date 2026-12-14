"""One-operation custody lifetime under synthetic authority and revocation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.services.experiment_cleanup_agent import Agent
from game_market_intel.services.experiment_token_custody import CustodyUnavailable

if TYPE_CHECKING:
    from test_experiment_token_custody import NEXT, ORIGINAL, SYNTHETIC, Rig
else:
    from tests.unit.test_experiment_token_custody import NEXT, ORIGINAL, SYNTHETIC, Rig


def launch(rig: Rig) -> Agent:
    store = rig.store
    return Agent(
        store.scope,
        store.journal,
        store.scope.mandate.until + timedelta(hours=1),
        store,
        rig.sink,
        ORIGINAL,
        NEXT,
        lambda: store.now,
    )


def test_only_a_cleanup_receipt_leaves_the_holder() -> None:
    rig = Rig()
    host = launch(rig)
    first = host.receive(SYNTHETIC)
    assert first.until == rig.store.scope.mandate.until
    assert first.stage == "sealed" and not first.destroyed and not first.revoked
    assert SYNTHETIC.decode() not in repr(first)
    assert not hasattr(first, "held")
    with pytest.raises(CustodyUnavailable):
        host.receive(SYNTHETIC)
    with pytest.raises(CustodyUnavailable):
        launch(rig)
    rig.store.cleanup = False
    with pytest.raises(CustodyUnavailable):
        host.cleanup()
    assert rig.sink.calls == 0
    rig.store.cleanup = True
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(lambda _: host.cleanup(), (0, 1))
    assert a == b == host.status()
    assert a.destroyed and a.revoked and rig.sink.calls == 1
    assert rig.store.grant and rig.store.grant.held is None


@pytest.mark.parametrize("failure", ["revoking", "timeout", "sealed"])
def test_cleanup_uncertainty_and_expiry_do_not_clear_the_old_risk(
    failure: str,
) -> None:
    rig = Rig()
    host = launch(rig)
    if failure == "sealed":
        rig.store.ack = "sealed"
    assert host.receive(SYNTHETIC).stage == "sealed"
    if failure == "revoking":
        rig.store.ack = "revoking"
        with pytest.raises(CustodyUnavailable):
            host.cleanup()
    elif failure == "timeout":
        rig.sink.timeout = True
        assert host.cleanup().stage == "uncertain"
    if failure != "sealed":
        with pytest.raises(CustodyUnavailable):
            host.cleanup()
    rig.store.now = rig.store.scope.mandate.until
    final = host.cleanup()
    assert final.destroyed and not final.revoked
    assert rig.sink.calls == int(failure == "timeout")


@pytest.mark.parametrize("failure", ["allowed", "read", "clock"])
def test_initialization_never_exposes_host_diagnostics(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig()
    store = rig.store

    def fail(*args: Any) -> Any:
        raise OSError(SYNTHETIC.decode())

    if failure != "clock":
        monkeypatch.setattr(store, failure, fail)
    with pytest.raises(CustodyUnavailable) as exc:
        Agent(
            store.scope,
            store.journal,
            store.scope.mandate.until,
            store,
            rig.sink,
            ORIGINAL,
            NEXT,
            fail if failure == "clock" else lambda: store.now,
        )
    assert not exc.value.__context__ and SYNTHETIC.decode() not in str(exc.value)
    assert not rig.sink.calls and store.grant is None


@pytest.mark.parametrize("failure", ["clock", "read"])
def test_expiry_interruptions_need_independent_disposal(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig()
    store = rig.store
    host = launch(rig)
    host.receive(SYNTHETIC)
    with pytest.raises(CustodyUnavailable):
        host.retire()

    def fail(scope: str) -> None:
        raise OSError(SYNTHETIC.decode())

    with monkeypatch.context() as patch:
        if failure == "read":
            store.now = store.scope.mandate.until
            patch.setattr(store, "read", fail)
        host._expire()
    assert store.grant and store.grant.held
    with pytest.raises(CustodyUnavailable):
        host.status()
    store.now = store.scope.mandate.until
    result = host.retire()
    assert result.destroyed and not result.revoked
    assert result == host.status() == host.retire()
    assert store.grant.held is None and not rig.sink.calls


def test_status_failure_never_exposes_registry_diagnostics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rig = Rig()
    host = launch(rig)
    host.receive(SYNTHETIC)

    def fail(scope: str) -> None:
        raise OSError(SYNTHETIC.decode())

    with monkeypatch.context() as patch:
        patch.setattr(rig.store, "read", fail)
        with pytest.raises(CustodyUnavailable) as exc:
            host.status()
        assert not exc.value.__context__ and SYNTHETIC.decode() not in str(exc.value)
    assert not rig.sink.calls
    assert host.cleanup().destroyed


@pytest.mark.parametrize("operation", ("create", "recover"))
def test_blocked_clock_does_not_hold_the_key_past_expiry(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    rig = Rig()
    host = launch(rig)
    cell = host._cell
    key = rig.scope.key
    if operation == "recover":
        host.receive(SYNTHETIC)
    entered, release = Event(), Event()

    def stalled() -> Any:
        entered.set()
        assert release.wait(5)
        return rig.store.now

    monkeypatch.setattr(cell, "_clock", stalled)
    with ThreadPoolExecutor(max_workers=2) as pool:
        if operation == "recover":
            pending = pool.submit(cell.recover, key, NEXT)
        else:
            pending = pool.submit(cell.create, key, rig.scope.mandate.until)
        try:
            assert entered.wait(2)
            rig.store.now = rig.scope.mandate.until
            pool.submit(host._expire).result(timeout=2)
            assert cell.closed()
        finally:
            release.set()
        with pytest.raises(CustodyUnavailable):
            pending.result(timeout=2)
    assert rig.sink.calls == 0
    host._timer.cancel()


def test_expiry_without_a_worker_never_contacts_the_provider() -> None:
    # The earlier expiry must win even if the worker never returns.
    rig = Rig()
    store = rig.store
    signal = Event()
    # Exercise the independent timer using the earlier supplier expiry.
    until = store.now + timedelta(milliseconds=300)
    original = store.replace

    def observed(*args: Any, **kwargs: Any) -> bool:
        result = original(*args, **kwargs)
        if store.grant and store.grant.stage == "destroyed":
            signal.set()
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(store, "replace", observed)
        host = Agent(
            store.scope,
            store.journal,
            until,
            store,
            rig.sink,
            ORIGINAL,
            NEXT,
            lambda: store.now,
        )
        # The three-second cleanup reserve is unavailable. Neither receipt
        # confirmation nor a missing cleanup grant can authorize business.
        store.cleanup = False
        with pytest.raises(CustodyUnavailable):
            host.receive(SYNTHETIC)
        store.now = until
        assert signal.wait(5)
        status = host.status()
        assert status.destroyed and not status.revoked
        assert store.grant and store.grant.held is None
        assert rig.sink.calls == 0
