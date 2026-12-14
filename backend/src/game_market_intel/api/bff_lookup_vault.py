"""Encrypted lookup cell for one keeper process. The metadata view holds no value."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_token_custody import (
    CustodyUnavailable,
    Envelope,
    Fact,
    Purpose,
    Scope,
    State,
)
from game_market_intel.services.lookup_snapshot import Inspection, seal_proof

from .bff_lookup_store import Store


def _receipt(scope: str, fact: Fact, commitment: str | None) -> str:
    if fact.stage == "sealed":
        if not commitment:
            raise CustodyUnavailable()
        return seal_proof(scope, fact.at, fact.worker, commitment)
    if fact.stage == "revoked":
        if not fact.proof:
            raise CustodyUnavailable()
        return fact.proof
    if fact.proof is not None:
        raise CustodyUnavailable()
    return digest(["lookup-custody-v1", scope, fact.model_dump(mode="json")])


def _state(view: Inspection, key: str) -> State | None:
    history: list[Fact] = []
    expiry = None
    commitment = None
    for row in view.facts:
        if not row.worker:
            continue
        if row.bound != key or row.worker not in (
            view.order.executor,
            view.order.custodian,
        ):
            raise CustodyUnavailable()
        fact = Fact.model_validate(
            dict(
                at=row.stamp,
                stage="revoking" if row.stage == "claim" else row.stage,
                worker=row.worker,
                proof=row.proof if row.stage == "revoked" else None,
            )
        )
        # A damaged cell cannot authorize recovery or decryption. Keep the
        # original scope, worker and expiry available for disposal and the
        # issuer's already-held value for a separately admitted emergency.
        if row.stage == "sealed":
            if row.worker != view.order.executor:
                raise CustodyUnavailable()
            if view.cell_digest and row.proof == _receipt(key, fact, view.cell_digest):
                commitment = view.cell_digest
        elif row.proof != _receipt(key, fact, None):
            raise CustodyUnavailable()
        if not history and row.stage == "receiving":
            expiry = row.expires
        history.append(fact)
    if not history and not view.cell_digest:
        return None
    if not expiry:
        raise CustodyUnavailable()
    sealed = any(f.stage == "sealed" for f in history)
    if view.cell_digest and (not sealed or history[-1].stage == "destroyed"):
        raise CustodyUnavailable()
    return State(key, expiry, tuple(history), commitment=commitment)


@dataclass(frozen=True, repr=False)
class Vault:
    """Use inside the cleanup host only. Neither capability is a decryption key."""

    store: Store
    receiver: bytes
    successor: bytes
    emergency: Callable[[], None]

    def _cap(self, worker: str) -> bytes:
        order = self.store.manifest.order
        if worker not in (order.executor, order.custodian):
            raise CustodyUnavailable()
        cap = self.receiver if worker == order.executor else self.successor
        if len(cap) != 32 or sha256(cap).hexdigest() != worker:
            raise CustodyUnavailable()
        return cap

    def read(self, key: str) -> State | None:
        view = self.store.current()
        if key != self.store.manifest.scope(view).key:
            raise CustodyUnavailable()
        return _state(view, key)

    def allowed(self, scope: Scope, worker: str, purpose: Purpose) -> bool:
        self._cap(worker)
        view = self.store.current()
        if scope != self.store.manifest.scope(view):
            return False
        if purpose == "destroy":
            return True
        if purpose == "observe":
            state = _state(view, scope.key)
            return bool(
                state
                and state.stage == "revoking"
                and state.history[-1].worker == worker
            )
        # A token received in flight still needs custody after withdrawal.
        if purpose == "receive" and worker != view.order.executor:
            return False
        return purpose in ("cleanup", "receive") and view.cleanup

    def prepare_emergency(self, scope: Scope, worker: str) -> None:
        if worker != self.store.manifest.order.executor or not self.allowed(
            scope, worker, "cleanup"
        ):
            raise CustodyUnavailable()
        self.emergency()
        view = self.store.current()
        if (
            not view.cleanup
            or self.store.manifest.snapshot(view).journal.events[-1].phase != "cleanup"
        ):
            raise CustodyUnavailable()

    def fetch(self, scope: Scope, worker: str) -> Envelope:
        with self.store.transaction() as s:
            raw = self.store.query(
                s,
                "SELECT gmi.lookup_cell(:request,:assignment,:clearance,:key,:cap)",
                key=scope.key,
                cap=self._cap(worker),
            )
            if not isinstance(raw, bytes) or not 29 <= len(raw) <= 4124:
                raise CustodyUnavailable()
            return Envelope(raw[:12], raw[12:])

    def replace(
        self, scope: Scope, prior: State | None, new: State, purpose: Purpose
    ) -> bool:
        last = new.history[-1]
        history = prior.history if prior else ()
        if (
            new.history[:-1] != history
            or new.scope != scope.key
            or (prior and prior.until != new.until)
            or (new.held is not None) != (last.stage == "sealed")
            or (
                purpose == "cleanup"
                and prior
                and not prior.commitment
                and (
                    last.stage != "revoking"
                    or last.worker != self.store.manifest.order.executor
                    or prior.stage not in ("unavailable", "sealed")
                )
            )
        ):
            return False
        if (purpose == "observe") != (last.stage in ("revoked", "uncertain")) or (
            (purpose == "destroy") != (last.stage == "destroyed")
        ):
            return False
        blob = new.held.nonce + new.held.ciphertext if new.held else None
        with self.store.transaction() as s:
            view = self.store.inspect(s)
            if (
                self.store.manifest.scope(view) != scope
                or _state(view, scope.key) != prior
                or (purpose in ("receive", "cleanup") and not view.cleanup)
                or (
                    purpose == "observe"
                    and (
                        not prior
                        or prior.stage != "revoking"
                        or prior.history[-1].worker != last.worker
                    )
                )
            ):
                return False
            return (
                self.store.query(
                    s,
                    "SELECT gmi.lookup_custody(:request,:assignment,:clearance,"
                    ":n,:stage,:key,:cap,:receipt,:at,:until,:blob)",
                    n=len(view.facts),
                    stage="claim" if last.stage == "revoking" else last.stage,
                    key=scope.key,
                    cap=self._cap(last.worker),
                    receipt=_receipt(
                        scope.key, last, new.held.commitment if new.held else None
                    ),
                    at=last.at,
                    until=new.until,
                    blob=blob,
                )
                is True
            )
