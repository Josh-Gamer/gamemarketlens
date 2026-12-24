"""Transfer one protected comparison from HTTP to the existing study worker.

The original authenticated queue entry, time limits, source permits and
worker fence remain authoritative. No HTTP request, cookie, mutation proof
or disconnect callback survives the commit. The journal owns recovery.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from contextvars import Context
from dataclasses import dataclass, field
from datetime import datetime
from threading import Event
from typing import Literal
from uuid import UUID

from sqlalchemy import Engine, text

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_timing import monitor

_OBSERVATION = BffResearchObservation()


@dataclass(frozen=True, repr=False)
class Recovery:
    proof: BusinessSessionAuthorization
    ticket: UUID
    cursor: str
    trigger_before: datetime
    verification_required: bool = False


def wake(
    engine: Engine, owner: UUID, study: UUID, seal: str, release: str
) -> Recovery | Literal[True] | None:
    """Pick up the same queue session once, after independent readiness.

    True means a task exists but no proof has been released. Commit before
    using the result. A failed commit never permits automatic retransmission.
    """
    with engine.begin() as conn:
        conn.exec_driver_sql("SET LOCAL statement_timeout='5s'")
        conn.exec_driver_sql("SET LOCAL lock_timeout='1s'")
        row = conn.scalar(
            text("SELECT gmi.study_comparison_wake(:o,:s,:p,:r)"),
            dict(o=owner, s=study, p=seal, r=release),
        )
    if row is None:
        return None
    if type(row) is dict and set(row) == {"waiting"} and row["waiting"] is True:
        return True
    if (
        type(row) is not dict
        or set(row)
        != {
            "ticket",
            "cursor",
            "session_id",
            "session_policy",
            "credential_digest",
            "session_deadline",
            "session_idle_deadline",
            "trigger_before",
            "auth",
        }
        or not all(type(v) is str and 0 < len(v) <= 160 for v in row.values())
        or row["auth"] not in ("authorized", "verification_required")
        or not all(
            re.fullmatch("[a-f0-9]{64}", row[k])
            for k in ("cursor", "credential_digest")
        )
    ):
        raise PermissionError("Invalid comparison pickup.")
    try:
        proof = BusinessSessionAuthorization(
            owner,
            UUID(row["session_id"]),
            bytes.fromhex(row["credential_digest"]),
            datetime.fromisoformat(row["session_deadline"]),
            row["session_policy"],
            datetime.fromisoformat(row["session_idle_deadline"]),
        )
        ticket = UUID(row["ticket"])
        until = datetime.fromisoformat(row["trigger_before"])
        if (
            not ticket.int
            or not proof.session.int
            or until.tzinfo is None
            or until > proof.admission_deadline
        ):
            raise ValueError
    except (ValueError, TypeError, SessionAuthorizationRequired):
        raise PermissionError("Unconfirmed comparison session.") from None
    return Recovery(
        proof, ticket, row["cursor"], until, row["auth"] == "verification_required"
    )


@dataclass(repr=False)
class Pickup:
    """Bound once at startup. A standby never carries the old HTTP context."""

    stop: Event = field(default_factory=Event)
    revalidate: Callable[[UUID], None] | None = None
    poll: Callable[[], Recovery | Literal[True] | None] | None = None

    def listen(
        self,
        busy: Callable[[], bool],
        consume: Callable[[Recovery], None],
    ) -> None:
        if self.poll is None:
            return
        try:
            while not self.stop.is_set() and not busy():
                item = self.poll()
                if item is not True:
                    if item is not None and not self.stop.is_set():
                        with authorization_scope(item.proof):
                            consume(item)
                    return
                # No connection or transaction spans the wait for the observer.
                self.stop.wait(1.0)
        except Exception as error:
            # Lost pickup/claim receipts require independent reconciliation.
            _OBSERVATION.study_failure(error)


class ComparisonNotReady(PermissionError):
    """The durable task does not allow this transition."""


@dataclass(repr=False)
class AdvanceConnection:
    """One HTTP advance. Only its checked claim can outlive the response."""

    disconnected: Callable[[], bool]
    clock: Callable[[], datetime]
    _proof: BusinessSessionAuthorization | None = field(
        default_factory=current_authorization, init=False
    )
    claimed: bool = field(default=False, init=False)

    def __call__(self) -> bool:
        if not self.claimed:
            return self.disconnected()
        self._session()
        return False

    def _session(self) -> None:
        # The request still runs the normal live authorization on every check.
        # Identity changes or a later touch cannot extend its original grant.
        proof = current_authorization()
        if (
            proof is None
            or self._proof is None
            or proof != self._proof
            or self.clock()
            >= min(proof.admission_deadline, self._proof.admission_deadline)
        ):
            raise SessionAuthorizationRequired()

    def accept(self) -> None:
        self._session()
        if self.claimed:
            raise PermissionError("Repeated study claim.")
        self.claimed = True


@dataclass(repr=False)
class ComparisonRequest:
    owner: UUID
    session: UUID
    clock: Callable[[], datetime]
    executor: ThreadPoolExecutor
    checks: Callable[[str], ExitStack]
    request: tuple[Callable[[], None], Callable[[], bool]] | None
    interrupted: Callable[[], None] | None = None
    _proof: BusinessSessionAuthorization | None = field(default=None, init=False)
    _recovery: tuple[UUID, str] | None = field(default=None, init=False)

    def cancelled(self) -> bool:
        return self.request is not None and self.request[1]()

    def authorize(self) -> None:
        if self.request is not None:
            self.request[0]()
            return
        # The authenticated unit of work checks the password and live SQL
        # guards for this exact session again on every protected transaction.
        proof = self._proof
        if (
            proof is None
            or current_authorization() is not proof
            or self.clock() >= proof.admission_deadline
        ):
            raise SessionAuthorizationRequired()

    def _admit(self) -> BusinessSessionAuthorization:
        proof = current_authorization()
        if (
            self.request is None
            or proof is None
            or (proof.owner, proof.session) != (self.owner, self.session)
            or self.clock() >= proof.admission_deadline
            or self.cancelled()
        ):
            raise PermissionError("Inactive comparison request.")
        return proof

    def resume(self, ticket: UUID, cursor: str) -> None:
        # Independent readback has just confirmed the original acceptance.
        # Losing the new HTTP response must not interrupt recovery mid-claim.
        self._proof = self._admit()
        self._recovery = ticket, cursor
        self.request = None

    def handoff(
        self,
        run: Run,
        cursor: str,
        finished: Callable[[Worker | None], None],
    ) -> None:
        worker = run.worker
        run.check()
        if (
            worker.ticket.lane != 2
            or worker.bridge.registration.comparison is None
            or worker.lease.head != run.sources.journal.head
        ):
            raise PermissionError("Inactive comparison handoff.")
        if self._recovery is None:
            proof = self._admit()
            if (
                worker.bridge.apply(
                    "comparison_accept", *worker.args(worker.lease.head), cursor
                )
                is not True
            ):
                raise RuntimeError("Comparison acceptance unconfirmed.")
            self.request = None
            self._proof = proof
        else:
            self.authorize()
            if self._recovery != (worker.ticket.ticket, cursor):
                raise PermissionError("Different comparison recovery.")
            self._recovery = None
        # Start in a clean context, carrying only the frozen server proof.
        self.executor.submit(Context().run, self._execute, run, cursor, finished)

    def _execute(
        self,
        run: Run,
        cursor: str,
        finished: Callable[[Worker | None], None],
    ) -> None:
        confirmed: Worker | None = None
        try:
            with (
                authorization_scope(self._proof),
                self.checks("advance"),
                monitor(_OBSERVATION.study_timing),
            ):
                self.authorize()
                worker = run.worker
                status = worker.bridge.apply(
                    "comparison_progress", worker.ticket.ticket, cursor
                )
                if status != "running":
                    raise PermissionError("Comparison requires reconciliation.")
                if asyncio.run(run.step(collect_only=True)) != "wait":
                    raise RuntimeError("Unconfirmed comparison proposal.")
                confirmed = run.worker
        except Exception as error:
            # Preserve failure and any committed evidence. Never resubmit.
            _OBSERVATION.study_failure(error)
        finally:
            self._proof = None
            finished(confirmed)
            if confirmed is None and self.interrupted is not None:
                self.interrupted()
