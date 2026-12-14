"""Single-operation custody inside an isolated cleanup process.

Only the process host constructs this object. Its registry, clock and fenced
revoker are trusted local adapters. Do not expose them to IPC. A new process
cannot recreate the old key or take over a business request.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from threading import Lock, Timer
from time import monotonic

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import Journal
from .experiment_token_custody import (
    MAX_HOLD,
    Custodian,
    CustodyUnavailable,
    Registry,
    Revoker,
    Scope,
    Stage,
    State,
)


@dataclass(frozen=True)
class Status:
    scope: Hash
    until: datetime
    stage: Stage
    revoked: Hash | None
    destroyed: bool


class _Cell:
    """Only the local cipher uses this interface. Drop access on either clock."""

    def __init__(
        self, scope: Hash, worker: Hash, until: datetime, clock: Callable[[], datetime]
    ) -> None:
        self._scope, self._worker = scope, worker
        self._clock, self._until = clock, until
        start = monotonic()
        now = clock()
        require_utc(now)
        if now >= until:
            raise CustodyUnavailable()
        self.end = start + (until - now).total_seconds()
        self._guard = Lock()
        self._closed = False
        self._value: bytes | None = None

    def _require(self, scope: Hash, now: datetime) -> None:
        if (
            self._closed
            or self._scope != scope
            or now >= self._until
            or monotonic() >= self.end
        ):
            raise CustodyUnavailable()

    def create(self, scope: Hash, until: datetime) -> bytes:
        # A remote clock must never delay the timer's destruction lock.
        now = self._clock()
        with self._guard:
            self._require(scope, now)
            if until != self._until or self._value is not None:
                raise CustodyUnavailable()
            self._value = os.urandom(32)
            return self._value

    def recover(self, scope: Hash, worker: Hash) -> bytes:
        now = self._clock()
        with self._guard:
            self._require(scope, now)
            if worker != self._worker or not self._value:
                raise CustodyUnavailable()
            return self._value

    def destroy(self, scope: Hash) -> bool:
        with self._guard:
            if scope != self._scope:
                return False
            self._closed = True
            self._value = None
            return True

    def closed(self) -> bool:
        with self._guard:
            return self._closed and self._value is None


def _guarded[T](read: Callable[[], T]) -> T:
    """Prevent registry or clock diagnostics from leaving the keeper."""
    try:
        return read()
    except Exception:
        pass
    raise CustodyUnavailable()


class Agent:
    """One operation. Its successor has no decode or business endpoint."""

    def __init__(
        self,
        scope: Scope,
        journal: Journal,
        expiry: datetime,
        store: Registry,
        revoker: Revoker,
        receiver: Hash,
        successor: Hash,
        clock: Callable[[], datetime],
    ) -> None:
        require_utc(expiry)

        def trusted_time() -> datetime:
            def checked() -> datetime:
                now = clock()
                require_utc(now)
                return now

            return _guarded(checked)

        if (
            receiver == successor
            or "0" * 64 in (receiver, successor)
            or not journal.events
            or journal.events[-1].phase != "issuing"
            or journal.events[-1].receipt != scope.issue
            or journal.events[-1].mandate != scope.mandate.key
            or journal.application != scope.mandate.binding.application
            or not _guarded(lambda: store.allowed(scope, receiver, "receive"))
            or _guarded(lambda: store.read(scope.key)) is not None
        ):
            raise CustodyUnavailable()
        self._scope, self._journal = scope, journal
        self._store, self._clock = store, trusted_time
        self._until = min(journal.events[-1].at + MAX_HOLD, scope.mandate.until, expiry)
        self._cell = _Cell(scope.key, successor, self._until, trusted_time)
        self._receiver = Custodian(store, self._cell, revoker, receiver, trusted_time)
        self._cleanup = Custodian(store, self._cell, revoker, successor, trusted_time)
        self._guard = Lock()
        self._received = False
        self._timer = Timer(max(0, self._cell.end - monotonic()), self._expire)
        self._timer.daemon = True
        self._timer.start()

    def _expire(self) -> None:
        # Cut off the key even if another thread is waiting on the registry.
        self._cell.destroy(self._scope.key)
        try:
            with self._guard:
                if self._received and self._clock() >= self._until:
                    self._cleanup.expire(self._scope)
        except Exception:
            # Only a positive, independent readback can certify destruction.
            return

    def _read(self) -> State:
        state = _guarded(lambda: self._store.read(self._scope.key))
        if not state:
            raise CustodyUnavailable()
        return state

    def _status(self, state: State) -> Status:
        # Never expose storage diagnostics at the process boundary.
        if (
            state.scope != self._scope.key
            or state.until != self._until
            or self._read() != state
        ):
            raise CustodyUnavailable()
        disposed = state.stage == "destroyed"
        if disposed:
            if (
                state.held is not None
                or state.commitment is not None
                or not self._cell.closed()
            ):
                raise CustodyUnavailable()
            self._timer.cancel()
        elif self._cell.closed() or self._clock() >= self._until:
            raise CustodyUnavailable()
        confirmed = next((f.proof for f in state.history if f.stage == "revoked"), None)
        return Status(state.scope, state.until, state.stage, confirmed, disposed)

    def receive(self, value: bytes) -> Status:
        with self._guard:
            if self._received or self._cell.closed():
                raise CustodyUnavailable()
            self._received = True
            state = self._receiver.receive(
                self._scope, self._journal, value, self._until
            )
            return self._status(state)

    def cleanup(self) -> Status:
        """The registry must fence the issuer before admitting the successor."""
        with self._guard:
            if not self._received:
                raise CustodyUnavailable()
            return self._status(self._cleanup.recover(self._scope))

    def retire(self) -> Status:
        """Explicitly reconcile an expired cell after an interrupted timer.

        Always read before disposal. Preserve uncertain revocations and never
        use this path to recover a key or to send a provider request.
        """
        with self._guard:
            if not self._received or self._clock() < self._until:
                raise CustodyUnavailable()
            return self._status(self._cleanup.expire(self._scope))

    def status(self) -> Status:
        """Return only independently confirmed non-secret facts."""
        with self._guard:
            return self._status(self._read())
