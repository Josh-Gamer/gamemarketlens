"""Only synthetic data and isolated key and receipt stores. No provider adapter."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Barrier, Lock
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_token_custody as vault

if TYPE_CHECKING:
    from test_experiment_authentication import empty, mandate, simulate
    from test_experiment_availability import END, NOW, register
else:
    from tests.unit.test_experiment_authentication import empty, mandate, simulate
    from tests.unit.test_experiment_availability import END, NOW, register

ORIGINAL = digest("original worker")
NEXT = digest("new deployment")
OTHER = digest("unrelated")
SYNTHETIC = b"fixture-for-redaction-only"


class _Crash(BaseException):
    """Outside the normal failure path."""


class Store:
    def __init__(self) -> None:
        review = register()
        ticket = mandate(1, review)
        self.journal = simulate(empty(), ticket, review, "reserved", "issuing")
        self.scope = vault.Scope(
            account=UUID(int=1), mandate=ticket, issue=self.journal.events[-1].receipt
        )
        self.now = NOW
        self.lock = Lock()
        self.grant: vault.State | None = None
        self.ack: vault.Stage | None = None
        self.crash: vault.Stage | None = None
        self.outage: vault.Stage | None = None
        self.cleanup = True
        self.held_reads = 0
        self.barrier: Barrier | None = None

    def read(self, key: str) -> vault.State | None:
        assert key == self.scope.key
        with self.lock:
            current = self.grant
            if current and current.stage == "sealed":
                self.held_reads += 1
        if self.barrier and current and current.stage == "sealed":
            self.barrier.wait(timeout=10)
        return current

    def allowed(self, scope: vault.Scope, worker: str, purpose: vault.Purpose) -> bool:
        if scope != self.scope or worker not in (ORIGINAL, NEXT):
            return False
        if purpose == "destroy":
            return True
        if purpose == "receive":
            return worker == ORIGINAL
        return self.cleanup

    def replace(
        self,
        scope: vault.Scope,
        prior: vault.State | None,
        new: vault.State,
        purpose: vault.Purpose,
    ) -> bool:
        with self.lock:
            if (
                not self.allowed(scope, new.history[-1].worker, purpose)
                or self.grant != prior
            ):
                return False
            if new.stage == self.outage:
                raise RuntimeError(SYNTHETIC)
            self.grant = new
            if new.stage == self.crash:
                raise _Crash()
            if new.stage == self.ack:
                raise TimeoutError(SYNTHETIC)
            return True


class Keys:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.entries: dict[str, tuple[bytes, datetime]] = {}
        self.unavailable = False
        self.fail_delete = False
        self.reads = 0

    def create(self, scope: str, until: datetime) -> bytes:
        if self.unavailable:
            raise RuntimeError(SYNTHETIC)
        assert scope not in self.entries
        key = os.urandom(32)
        self.entries[scope] = (key, until)
        return key

    def recover(self, scope: str, worker: str) -> bytes:
        state = self.store.grant
        assert state and state.stage == "recovering"
        assert state.scope == scope and state.history[-1].worker == worker
        if self.unavailable:
            raise RuntimeError(SYNTHETIC)
        self.reads += 1
        key, until = self.entries[scope]
        assert self.store.now < until
        return key

    def destroy(self, scope: str) -> bool:
        if self.fail_delete:
            return False
        self.entries.pop(scope, None)
        return scope not in self.entries


class Sink:
    def __init__(self) -> None:
        self.calls = 0
        self.timeout = False

    def revoke(self, scope: vault.Scope, token: bytes, until: datetime) -> str:
        self.calls += 1
        if self.timeout:
            raise TimeoutError(SYNTHETIC)
        assert token == SYNTHETIC
        return digest(["revocation", scope.key])


class Rig:
    def __init__(self) -> None:
        self.store = Store()
        self.keys = Keys(self.store)
        self.sink = Sink()
        self.scope = self.store.scope

    def host(self, worker: str = NEXT) -> vault.Custodian:
        return vault.Custodian(
            self.store, self.keys, self.sink, worker, lambda: self.store.now
        )

    def receive(self, expires: datetime = END) -> vault.State:
        return self.host(ORIGINAL).receive(
            self.scope, self.store.journal, SYNTHETIC, expires
        )

    def stages(self) -> list[vault.Stage]:
        assert self.store.grant
        return [row.stage for row in self.store.grant.history]


def test_confirmed_encryption_restart_one_winner_no_replayed_work() -> None:
    rig = Rig()
    rig.store.ack = "sealed"
    state = rig.receive()
    assert state.held and SYNTHETIC not in state.held.ciphertext
    assert state.stage == "sealed" and rig.store.held_reads == 1
    assert SYNTHETIC.decode() not in repr(state)
    assert all(SYNTHETIC.decode() not in f.model_dump_json() for f in state.history)
    rig.store.barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(rig.host(w).sweep, [rig.scope, rig.scope])
            for w in (ORIGINAL, NEXT)
        ]
        results = [j.result()[rig.scope.key] for j in jobs]
    assert results.count("destroyed") == results.count(None) == 1
    assert rig.keys.reads == rig.sink.calls == 1
    assert rig.stages() == [
        "receiving",
        "sealed",
        "recovering",
        "revoking",
        "revoked",
        "destroyed",
    ]
    assert not rig.keys.entries and rig.host().recover(rig.scope).held is None
    with pytest.raises(vault.CustodyUnavailable):
        rig.receive()
    assert rig.sink.calls == 1


@pytest.mark.parametrize("cut", ("receiving", "sealed"))
def test_loss_before_and_after_storage(cut: vault.Stage) -> None:
    rig = Rig()
    rig.store.crash = cut
    with pytest.raises(_Crash):
        rig.receive()
    ready = cut == "sealed"
    outcome = rig.host().sweep([rig.scope])
    assert outcome[rig.scope.key] == ("destroyed" if ready else None)
    assert rig.sink.calls == int(ready)
    rig.store.now = END
    assert rig.host().recover(rig.scope).stage == "destroyed"
    assert ("revoked" in rig.stages()) == ready


@pytest.mark.parametrize("outage", ("storage", "key"))
def test_failure_stops_business_attempts_only_permitted_cleanup(
    outage: str, caplog: pytest.LogCaptureFixture
) -> None:
    rig = Rig()
    if outage == "storage":
        rig.store.outage = "sealed"
    else:
        rig.keys.unavailable = True
    with pytest.raises(vault.CustodyUnavailable) as caught:
        rig.receive()
    assert caught.value.__context__ is None
    assert SYNTHETIC.decode() not in str(caught.value) + caplog.text
    assert rig.stages() == [
        "receiving",
        "unavailable",
        "revoking",
        "revoked",
        "destroyed",
    ]
    assert rig.sink.calls == 1 and not rig.keys.entries


@pytest.mark.parametrize("lost", ("revoking", "recovering", "response"))
def test_unknown_does_not_free_a_grant_or_replay(lost: str) -> None:
    rig = Rig()
    rig.receive()
    if lost == "response":
        rig.sink.timeout = True
        assert rig.host().recover(rig.scope).stage == "uncertain"
    else:
        rig.store.ack = "revoking" if lost == "revoking" else "recovering"
        with pytest.raises(vault.CustodyUnavailable):
            rig.host().recover(rig.scope)
    assert rig.host().sweep([rig.scope]) == {rig.scope.key: None}
    rig.store.now = END
    state = rig.host().recover(rig.scope)
    assert not rig.keys.entries and state.held is None
    assert rig.sink.calls == int(lost == "response")
    assert rig.stages()[-1] == "destroyed" and "revoked" not in rig.stages()


def test_mandate_ownership_expiry_and_revocation_are_independent() -> None:
    rig = Rig()
    # A lost response has no locally recoverable value.
    assert rig.host().sweep([rig.scope]) == {rig.scope.key: None}
    with pytest.raises(vault.CustodyUnavailable):
        rig.receive(NOW)
    state = rig.receive(NOW + timedelta(seconds=12))
    assert state.until == NOW + timedelta(seconds=12)
    with pytest.raises(vault.CustodyUnavailable):
        rig.host(OTHER).recover(rig.scope)
    for edit in (
        {"application": OTHER},
        {"credential": OTHER},
        {"environment": OTHER},
        {"operation": OTHER},
        {"feature": "lookup"},
        {"subject": OTHER},
    ):
        original = rig.scope.mandate
        updated = original.binding.model_copy(update=edit)
        ticket = original.model_copy(update={"binding": updated})
        with pytest.raises(vault.CustodyUnavailable):
            rig.host().recover(rig.scope.model_copy(update={"mandate": ticket}))
    with pytest.raises(vault.CustodyUnavailable):
        rig.host().recover(rig.scope.model_copy(update={"account": UUID(int=2)}))
    rig.store.cleanup = False
    with pytest.raises(vault.CustodyUnavailable):
        rig.host().recover(rig.scope)
    rig.store.now = state.until
    rig.keys.fail_delete = True
    with pytest.raises(vault.CustodyUnavailable):
        rig.host().recover(rig.scope)
    assert rig.stages()[-1] == "sealed"
    rig.keys.fail_delete = False
    assert rig.host().recover(rig.scope).held is None
    assert rig.keys.reads == rig.sink.calls == 0
    assert rig.stages() == ["receiving", "sealed", "destroyed"]


@pytest.mark.parametrize("fault", ("key", "ciphertext", "deadline"))
def test_recovery_failures_do_not_expose_or_forward_a_value(fault: str) -> None:
    rig = Rig()
    original = rig.receive()
    assert original.held
    if fault == "key":
        rig.keys.unavailable = True
    elif fault == "deadline":
        rig.store.grant = replace(original, until=END - timedelta(seconds=1))
    else:
        rig.store.grant = replace(
            original, held=replace(original.held, ciphertext=b"corrupt")
        )
    with pytest.raises(vault.CustodyUnavailable) as error:
        rig.host().recover(rig.scope)
    assert error.value.__context__ is None and not rig.sink.calls
    rig.store.now = END
    assert rig.host().recover(rig.scope).held is None
    assert "revoked" not in rig.stages()
