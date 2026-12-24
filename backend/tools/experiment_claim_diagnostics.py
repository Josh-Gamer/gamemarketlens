"""Per-claim observations, independent of the permission and replay decisions."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from math import isfinite
from threading import Lock
from time import monotonic

from sqlalchemy import Connection, event

from tools.database_diagnostics import Stage, record_failure

_PHASES = {
    "operator_prewarm": Stage.PREFLIGHT,
    "operator_dns": Stage.DNS,
    "operator_connect": Stage.CONNECT,
    "operator_reuse": Stage.IDENTITY,
    "operator_idle": Stage.IDENTITY,
    "operator_handoff": Stage.IDENTITY,
    "operator_probe": Stage.IDENTITY,
    "operator_reconcile": Stage.RECONCILE,
    "operator_reconnect": Stage.PREFLIGHT,
    "operator_role": Stage.IDENTITY,
    "operator_principal": Stage.IDENTITY,
    "eligibility_first": Stage.READ,
    "eligibility_second": Stage.READ,
    "lease_wait": Stage.READ,
    "lease_final": Stage.READ,
    "observation": Stage.READ,
    "snapshot": Stage.READ,
    "source": Stage.READ,
    "worker": Stage.READ,
    "audit": Stage.READ,
    "preflight": Stage.PREFLIGHT,
    "baseline": Stage.READ,
    "readback": Stage.READBACK,
    "reader_identity": Stage.IDENTITY,
    "receipt": Stage.READ,
    "reader_rollback": Stage.ROLLBACK,
    "journal": Stage.PREFLIGHT,
    "review_current": Stage.PREFLIGHT,
    "review": Stage.READ,
    "review_validation": Stage.PREFLIGHT,
    "review_freshness": Stage.PREFLIGHT,
    # Covers handoff, authentication and submission. Only a real connection
    # attempt may interpret a deadline or an SSL detail as a dial failure.
    "operator_session": Stage.PREFLIGHT,
    "operator_identity": Stage.IDENTITY,
    "operator_approval": Stage.PREFLIGHT,
    "operator_current": Stage.PREFLIGHT,
    "marker": Stage.PREFLIGHT,
    "send_current": Stage.PREFLIGHT,
    "send_original": Stage.PREFLIGHT,
    "endorsement": Stage.WRITE,
    "commit_clock": Stage.READ,
    "commit_approval": Stage.PREFLIGHT,
    "commit_current": Stage.PREFLIGHT,
    "commit": Stage.COMMIT,
    "writer_rollback": Stage.ROLLBACK,
    "reconcile": Stage.RECONCILE,
}


def _milliseconds(seconds: float | None) -> str:
    if (
        type(seconds) not in (float, int)
        or seconds is None
        or not -1e12 < seconds < 1e12
        or not isfinite(seconds)
    ):
        return "-"
    return str(int(seconds * 1000))


class ClaimDiagnostics:
    """Use one instance per attempt. Nested durations must not be summed."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._events: list[str] = []
        self._first = "-"
        self._write = "no"
        self._commit = "no"
        self._baseline = "not_checked"
        self._readback = "not_checked"

    def record(
        self,
        phase: str,
        began: float,
        *,
        remaining: float | None = None,
        error: BaseException | None = None,
    ) -> None:
        """Record local monotonic durations and optional guard margins in seconds."""
        if type(phase) is not str or phase not in _PHASES:
            raise ValueError("Unrecognized claim phase.")
        now = monotonic()
        if type(began) not in (float, int) or not 0 <= began <= now:
            raise ValueError("Invalid claim timer.")
        detail = "ok"
        if error is not None:
            # Keep the original failure even if the driver's diagnostic is unreadable.
            try:
                issue = record_failure(error, _PHASES[phase], began, frozenset())
            except Exception:
                detail = "type=unavailable SQLSTATE=- cause=unknown line=0"
            else:
                category = issue.category
                if isinstance(error, PermissionError):
                    category = "permission"
                detail = (
                    f"type={category} SQLSTATE={issue.code} cause={issue.cause} "
                    f"line={issue.line}"
                )
        timing = (
            f"elapsed_ms={_milliseconds(now - began)} "
            f"remaining_ms={_milliseconds(remaining)}"
        )
        with self._lock:
            if error is not None and self._first == "-":
                self._first = phase
            self._events.append(f"stage={phase} {detail} {timing}")

    @contextmanager
    def step(self, phase: str, *, remaining: float | None = None) -> Iterator[None]:
        began = monotonic()
        try:
            yield
        except BaseException as exc:
            self.record(phase, began, remaining=remaining, error=exc)
            raise
        else:
            self.record(phase, began, remaining=remaining)

    def observed(self, found: bool | None, *, baseline: bool) -> None:
        result = "unknown" if found is None else "matched" if found else "absent"
        with self._lock:
            if baseline:
                self._baseline = result
            else:
                self._readback = result

    @contextmanager
    def endorsement(self, connection: Connection) -> Iterator[None]:
        """Watch execute() only. Driver clock probes bypass before_execute."""

        def attempted(*_: object) -> None:
            with self._lock:
                self._write = "yes"

        # An opaque adapter cannot establish whether execute() was reached.
        watched = issubclass(type(connection), Connection)
        if watched:
            event.listen(connection, "before_execute", attempted)
        else:
            with self._lock:
                self._write = "unknown"
        try:
            with self.step("endorsement"):
                yield
        finally:
            if watched:
                event.remove(connection, "before_execute", attempted)

    def commit(self, connection: Connection) -> None:
        with self.step("commit"):
            with self._lock:
                self._commit = "attempted"
            connection.commit()
            with self._lock:
                self._commit = "acknowledged"

    def safe(self) -> str:
        """An absent row does not rule out an in-flight transaction."""
        with self._lock:
            return (
                f"first_error={self._first} write_attempted={self._write} "
                f"commit={self._commit} baseline={self._baseline} "
                f"readback={self._readback} " + " | ".join(self._events)
            )
