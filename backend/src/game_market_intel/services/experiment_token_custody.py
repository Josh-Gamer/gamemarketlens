"""Short lived, per-turn cleanup custody. No provider or production key adapter.

The application coordinator journals the one issue attempt before calling
receive. It retains its original value for that group only. This component
never returns a recovered token to a business caller, even after a restart.
The host must enforce the fence and original permissions in the shared store,
and independently charge every request, including a recovery revocation.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal, Protocol, runtime_checkable
from uuid import UUID

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import Journal, Mandate

# Upper bound for the isolated adapter. No retention past an earlier deadline.
MAX_HOLD = timedelta(minutes=5)
type Stage = Literal[
    "receiving",
    "sealed",
    "unavailable",
    "recovering",
    "revoking",
    "revoked",
    "uncertain",
    "destroyed",
]
type Purpose = Literal["receive", "cleanup", "observe", "destroy"]


class Scope(Frozen):
    """Immutable, externally authorized account and original issue permit."""

    account: UUID
    mandate: Mandate
    issue: Hash

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Fact(Frozen):
    at: datetime
    stage: Stage
    worker: Hash
    proof: Hash | None = None


@dataclass(frozen=True, repr=False)
class Envelope:
    nonce: bytes
    ciphertext: bytes

    @property
    def commitment(self) -> Hash:
        return sha256(self.nonce + self.ciphertext).hexdigest()


@runtime_checkable
class CellReader(Protocol):
    def fetch(self, scope: Scope, worker: Hash) -> Envelope:
        """Retrieve only after an independently confirmed seal or takeover."""
        ...


@runtime_checkable
class EmergencyRegistration(Protocol):
    def prepare_emergency(self, scope: Scope, worker: Hash) -> None:
        """Confirm cleanup authority before taking the claim timestamp."""
        ...


@dataclass(frozen=True)
class State:
    scope: Hash
    until: datetime
    history: tuple[Fact, ...]
    held: Envelope | None = field(default=None, repr=False)
    commitment: Hash | None = None

    @property
    def stage(self) -> Stage:
        return self.history[-1].stage


class Registry(Protocol):
    """Trusted shared store. Never persist a value outside the encrypted cell."""

    def read(self, key: Hash) -> State | None:
        """Fresh independent read. No local write-through cache."""
        ...

    def allowed(self, scope: Scope, worker: Hash, purpose: Purpose) -> bool:
        """Check live ACL, pinned original owner, admission and worker fence."""
        ...

    def replace(
        self,
        scope: Scope,
        prior: State | None,
        new: State,
        purpose: Purpose,
    ) -> bool:
        """Recheck authority and clock atomically. False indicates lost race.

        Uniqueness is per application and operation, including after disposal.
        The revoking transition consumes the sole cleanup permit. A takeover
        requires the original business worker fenced, not just a new process.
        Only facts are append-only. Destruction erases the encrypted cell.
        """
        ...


class KeyService(Protocol):
    """Separate, non-exporting-at-rest authority for one data key per scope."""

    def create(self, scope: Hash, until: datetime) -> bytes:
        """Create once, 256 random bits. Expire even on host failure."""
        ...

    def recover(self, scope: Hash, worker: Hash) -> bytes:
        """Only the fenced cleanup worker can obtain the unexpired key."""
        ...

    def destroy(self, scope: Hash) -> bool:
        """Return true only on independently confirmed absence."""
        ...


class Revoker(Protocol):
    def revoke(self, scope: Scope, token: bytes, until: datetime) -> Hash:
        """Exactly one admitted cleanup. Return its confirmed receipt or raise."""
        ...


class CustodyUnavailable(RuntimeError):
    """Reconcile from independent reads. Do not replay a write or a request."""

    def __init__(self) -> None:
        super().__init__("Custody not confirmed. Preserve the grant reservation.")


def _aad(key: Hash, until: datetime) -> bytes:
    return f"gml-cleanup-v1/{key}/{until.isoformat()}".encode("ascii")


def _checked(key: bytes) -> AESGCM:
    if type(key) is not bytes or len(key) != 32:
        raise CustodyUnavailable()
    return AESGCM(key)


@dataclass(frozen=True, repr=False)
class Custodian:
    store: Registry
    keys: KeyService
    revoker: Revoker
    worker: Hash
    clock: Callable[[], datetime]

    def _time(self, scope: Scope, purpose: Purpose) -> datetime:
        now = self.clock()
        require_utc(now)
        if (
            Scope.model_validate_json(scope.model_dump_json()) != scope
            or scope.account.int == 0
            or "0" * 64 in (scope.issue, self.worker)
            or not self.store.allowed(scope, self.worker, purpose)
        ):
            raise CustodyUnavailable()
        ticket = scope.mandate
        if purpose in ("receive", "cleanup") and not ticket.opens <= now < ticket.until:
            raise CustodyUnavailable()
        return now

    def _append(
        self,
        scope: Scope,
        prior: State | None,
        until: datetime,
        stage: Stage,
        purpose: Purpose,
        *,
        held: Envelope | None = None,
        proof: Hash | None = None,
    ) -> State:
        now = self._time(scope, purpose)
        if purpose == "observe" and (
            stage not in ("revoked", "uncertain")
            or not prior
            or prior.stage != "revoking"
            or prior.history[-1].worker != self.worker
        ):
            raise CustodyUnavailable()
        if prior and (
            prior.scope != scope.key
            or prior.until != until
            or now < prior.history[-1].at
        ):
            raise CustodyUnavailable()
        if stage in ("sealed", "recovering", "revoking") and now >= until:
            raise CustodyUnavailable()
        facts = prior.history if prior else ()
        event = Fact(at=now, stage=stage, worker=self.worker, proof=proof)
        proposed = State(scope.key, until, (*facts, event), held)
        try:
            if not self.store.replace(scope, prior, proposed, purpose):
                raise CustodyUnavailable()
        except CustodyUnavailable:
            raise
        except Exception:
            # Only this unique worker's exact successor can resolve an ACK loss.
            # A revocation handoff cannot be inferred from an identical write.
            if stage in ("recovering", "revoking"):
                raise CustodyUnavailable() from None
        if isinstance(self.store, CellReader):
            pin = prior.commitment if prior and stage != "destroyed" else None
            proposed = replace(
                proposed, held=None, commitment=held.commitment if held else pin
            )
        if self.store.read(scope.key) != proposed:
            raise CustodyUnavailable()
        return proposed

    def _open(self, scope: Scope, state: State) -> Envelope:
        if isinstance(self.store, CellReader):
            cell = self.store.fetch(scope, self.worker)
            if state.held is not None or cell.commitment != state.commitment:
                raise CustodyUnavailable()
            return cell
        if not state.held:
            raise CustodyUnavailable()
        return state.held

    def receive(
        self, scope: Scope, journal: Journal, token: bytes, expires: datetime
    ) -> State:
        """Before validation or business. Only a confirmed seal permits progress."""
        try:
            now = self._time(scope, "receive")
            require_utc(expires)
            ticket = scope.mandate
            permit = journal.events[-1]
            if (
                journal.application != ticket.binding.application
                or permit.mandate != ticket.key
                or permit.operation != ticket.binding.operation
                or permit.phase != "issuing"
                or permit.receipt != scope.issue
                or not ticket.opens <= permit.at <= now
                or self.store.read(scope.key) is not None
                or type(token) is not bytes
                or not 0 < len(token) <= 4096
            ):
                raise CustodyUnavailable()
            until = min(permit.at + MAX_HOLD, ticket.until, expires)
            if now >= until:
                raise CustodyUnavailable()
            pending = self._append(scope, None, until, "receiving", "receive")
            try:
                cipher = _checked(self.keys.create(scope.key, until))
                nonce = os.urandom(12)
                encrypted = cipher.encrypt(nonce, token, _aad(scope.key, until))
                cell = Envelope(nonce, encrypted)
                saved = self._append(
                    scope, pending, until, "sealed", "receive", held=cell
                )
                reserve = timedelta(seconds=ticket.cleanup_seconds)
                if self._time(scope, "receive") + reserve >= until:
                    raise CustodyUnavailable()
                # Verify the readback with the issue-bound key before proceeding.
                cell = self._open(scope, saved)
                if (
                    cipher.decrypt(cell.nonce, cell.ciphertext, _aad(scope.key, until))
                    != token
                ):
                    raise CustodyUnavailable()
                return saved
            except Exception:
                # Still have the live value. Never bypass the cleanup fence when
                # the store or ownership is uncertain, even in this process.
                current = self.store.read(scope.key)
                if current == pending:
                    current = self._append(
                        scope, pending, until, "unavailable", "receive"
                    )
                if (
                    current
                    and current.stage in ("unavailable", "sealed")
                    and current.scope == pending.scope
                    and current.until == pending.until
                    and current.history[:-1] == pending.history
                    and current.history[-1].worker == self.worker
                ):
                    if isinstance(self.store, EmergencyRegistration):
                        self.store.prepare_emergency(scope, self.worker)
                    self._revoke(scope, current, token)
        except Exception:
            pass
        raise CustodyUnavailable()

    def _revoke(self, scope: Scope, state: State, value: bytes) -> State:
        claimed = self._append(
            scope, state, state.until, "revoking", "cleanup", held=state.held
        )
        receipt = None
        try:
            if self._time(scope, "cleanup") < state.until:
                result = self.revoker.revoke(scope, value, state.until)
                if result != "0" * 64:
                    receipt = Fact(
                        at=claimed.history[-1].at,
                        stage="revoked",
                        worker=self.worker,
                        proof=result,
                    ).proof
        except Exception:
            pass
        final = self._append(
            scope,
            claimed,
            state.until,
            "revoked" if receipt else "uncertain",
            "observe",
            proof=receipt,
            held=state.held,
        )
        return self._destroy(scope, final) if receipt else final

    def _destroy(self, scope: Scope, state: State) -> State:
        self._time(scope, "destroy")
        if not self.keys.destroy(scope.key):
            raise CustodyUnavailable()
        return self._append(scope, state, state.until, "destroyed", "destroy")

    def expire(self, scope: Scope) -> State:
        """Timer-only disposal. Never contact the supplier, even on clock skew."""
        try:
            now = self._time(scope, "destroy")
            state = self.store.read(scope.key)
            if (
                not state
                or state.scope != scope.key
                or state.until > scope.mandate.until
                or now < max(state.until, state.history[-1].at)
            ):
                raise CustodyUnavailable()
            if state.stage == "destroyed":
                return state
            return self._destroy(scope, state)
        except Exception:
            pass
        raise CustodyUnavailable()

    def recover(self, scope: Scope) -> State:
        """Take over cleanup alone. Never reissue or infer revocation."""
        try:
            now = self._time(scope, "destroy")
            state = self.store.read(scope.key)
            if (
                not state
                or state.scope != scope.key
                or state.until > scope.mandate.until
                or now < state.history[-1].at
            ):
                raise CustodyUnavailable()
            if state.stage == "destroyed":
                return state
            if now >= state.until or state.stage == "revoked":
                return self._destroy(scope, state)
            if state.stage != "sealed" or (
                state.held is None and state.commitment is None
            ):
                raise CustodyUnavailable()
            if self._time(scope, "cleanup") >= state.until:
                raise CustodyUnavailable()
            claimed = self._append(
                scope, state, state.until, "recovering", "cleanup", held=state.held
            )
            if self._time(scope, "cleanup") >= state.until:
                raise CustodyUnavailable()
            cell = self._open(scope, claimed)
            cipher = _checked(self.keys.recover(scope.key, self.worker))
            value = cipher.decrypt(
                cell.nonce, cell.ciphertext, _aad(scope.key, state.until)
            )
            return self._revoke(scope, claimed, value)
        except Exception:
            pass
        raise CustodyUnavailable()

    def sweep(self, unfinished: Iterable[Scope]) -> dict[Hash, Stage | None]:
        """Consume the store's bounded restart inventory. None means unresolved."""
        results: dict[Hash, Stage | None] = {}
        for scope in unfinished:
            if scope.key in results:
                continue
            try:
                results[scope.key] = self.recover(scope).stage
            except CustodyUnavailable:
                results[scope.key] = None
        return results
