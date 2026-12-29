"""One durable turn per application. No supplier or operator entry point.

The controller, not the worker, supplies the assignment, live restrictions,
reservation and independent custody receipt. Every participant must serialize
on the same application, including cleanup, deployment changes and withdrawal.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from time import monotonic
from typing import Protocol
from uuid import UUID

from pydantic import Field, StrictBool

from game_market_intel.authentication.password_revalidation_scope import (
    execution_deadline,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import (
    Event,
    Journal,
    Mandate,
    Phase,
    Send,
    dispatch_deadline,
    is_request,
    transition,
)
from .experiment_availability import Review
from .experiment_lookup import Release
from .experiment_quiescence import Consumer
from .experiment_token_custody import MAX_HOLD, Scope

_NULL = "0" * 64


class Assignment(Frozen):
    """Bound externally to one specific consumer of one approved inventory."""

    account: UUID
    fleet: Hash
    generation: Hash
    consumer: Consumer
    ticket: Mandate

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def check(self) -> None:
        b = self.ticket.binding
        c = self.consumer
        if (
            self.account.int == 0
            or _NULL in (self.fleet, self.generation)
            or (b.environment, b.deployment, b.worker)
            != (c.environment, c.deployment, c.worker)
            or b.feature not in c.features
            or len(set(c.features)) != len(c.features)
        ):
            raise PermissionError("Incorrect application owner or consumer.")


class Seal(Frozen):
    """The custody authority attests successful encryption and key readback."""

    scope: Hash
    proof: Hash
    until: datetime


class Control(Frozen):
    """Live snapshot, never a worker-provided grant or a headroom estimate."""

    assignment: Hash
    revision: int = Field(strict=True, ge=1)
    review: Hash
    enabled: StrictBool
    cleanup: StrictBool
    remaining: int = Field(strict=True, ge=0, le=4)
    ceiling: int = Field(strict=True, ge=1, le=25)
    seal: Seal | None
    source_end: datetime | None = None

    @staticmethod
    def business_open(phase: Phase) -> bool:
        """A source permit becoming settled never re-enables terminal work."""
        return phase in (
            "reserved",
            "issuing",
            "granted",
            "validating",
            "validated",
            "querying",
        )


class Snapshot(Frozen):
    control: Control
    journal: Journal
    at: datetime

    @property
    def key(self) -> Hash:
        # Reading at a later instant does not change a committed state.
        return digest([self.control.model_dump(mode="json"), self.journal.key])


class Register(Protocol):
    def read(self, application: Hash) -> Snapshot:
        """Independent transaction with the store clock."""
        ...

    def handoff(self, application: Hash) -> AbstractAsyncContextManager[Snapshot]:
        """Serialize with withdrawal and replacement at the final egress boundary.

        A prior change must be seen, and a later one must treat this marker as
        in flight. Keep the exclusion until the sender stops, without an open
        database transaction. An unavailable egress fence must deny the turn.
        """
        ...

    def commit(
        self, application: Hash, decide: Callable[[Snapshot], Snapshot]
    ) -> Snapshot:
        """Lock the application before reading, compare and append exactly once.

        Return only after commit. A failed acknowledgement never permits
        execution, even if a later inspection matches the intended write.
        """
        ...


class Unconfirmed(RuntimeError):
    """Read current state independently. No implicit retry or release."""


@dataclass(frozen=True, repr=False)
class Turn:
    register: Register
    assignment: Assignment
    review: Review
    release: Release | None = None

    @property
    def application(self) -> Hash:
        return self.assignment.ticket.binding.application

    def _next(
        self,
        view: Snapshot,
        *,
        expected: Hash,
        phase: Phase,
        receipt: Hash,
        until: datetime | None,
    ) -> Snapshot:
        clock = view.at
        require_utc(clock)
        limits = view.control
        ticket = self.assignment.ticket
        self.assignment.check()
        send = is_request(phase)
        if (
            view.key != expected
            or limits.assignment != self.assignment.key
            or view.journal.application != self.application
            or Snapshot.model_validate_json(view.model_dump_json()) != view
            or Assignment.model_validate_json(self.assignment.model_dump_json())
            != self.assignment
        ):
            raise PermissionError("Stale state, wrong consumer or changed assignment.")
        if limits.source_end is not None and (send or phase == "reserved"):
            require_utc(limits.source_end)
            reserve = 0 if phase == "revoking" else ticket.cleanup_seconds
            if clock + timedelta(seconds=reserve) >= limits.source_end:
                raise PermissionError("Source lease exhausted.")
        if phase in ("reserved", "issuing", "validating", "querying"):
            authority = self.review.key
            if self.release is not None:
                release = self.release
                d = release.decision
                if (
                    d.assignment != self.assignment.key
                    or d.account != self.assignment.account
                    or d.generation != self.assignment.generation
                    or release.population.key != self.assignment.fleet
                    or self.assignment.consumer not in release.population.members
                ):
                    raise PermissionError("Unbound single-lookup worker.")
                authority = release.key
            if not limits.enabled or not limits.cleanup or limits.review != authority:
                raise PermissionError("New work or cleanup is not covered.")
        if phase == "revoking" and not limits.cleanup:
            raise PermissionError("No current cleanup authority.")
        if phase in ("validating", "querying"):
            self._sealed(view, cleanup=False)
        if phase == "revoking":
            if limits.seal is not None:
                self._sealed(view, cleanup=True)
            if clock >= self._cleanup_deadline(view):
                raise PermissionError("Cleanup deadline exceeded.")
        event = Event(
            operation=ticket.binding.operation,
            mandate=ticket.key,
            phase=phase,
            at=clock,
            receipt=receipt,
            valid_until=until,
        )
        following = transition(
            view.journal,
            ticket,
            event,
            previous=view.journal.key,
            expected=ticket.key,
            review=self.review,
            ceiling=limits.ceiling,
            remaining=limits.remaining,
            release=self.release,
        )
        end = limits.source_end
        enabled = limits.enabled
        if end is not None:
            if until is not None:
                end = min(end, until)
            enabled = (
                enabled
                and Control.business_open(phase)
                and clock + timedelta(seconds=ticket.cleanup_seconds) < end
            )
        return Snapshot(
            journal=following,
            control=limits.model_copy(
                update={
                    "revision": limits.revision + 1,
                    "enabled": enabled,
                    "source_end": end,
                    "remaining": limits.remaining - int(send),
                }
            ),
            at=clock,
        )

    def _cleanup_deadline(self, view: Snapshot) -> datetime:
        """Emergency cleanup after failed sealing still has a hard deadline."""
        ticket = self.assignment.ticket
        rows = [e for e in view.journal.events if e.mandate == ticket.key]
        (issue,) = (e for e in rows if e.phase == "issuing")
        return min(
            ticket.until,
            issue.at + MAX_HOLD,
            *(e.valid_until for e in rows if e.valid_until is not None),
        )

    def _sealed(self, view: Snapshot, *, cleanup: bool) -> None:
        ticket = self.assignment.ticket
        issue = [
            e
            for e in view.journal.events
            if e.mandate == ticket.key and e.phase == "issuing"
        ]
        seal = view.control.seal
        if len(issue) != 1 or not seal or seal.proof == _NULL:
            raise PermissionError("Missing custody confirmation.")
        scope = Scope(
            account=self.assignment.account, mandate=ticket, issue=issue[0].receipt
        )
        require_utc(seal.until)
        reserve = 0 if cleanup else ticket.cleanup_seconds
        if (
            seal.scope != scope.key
            or seal.until > min(ticket.until, issue[0].at + MAX_HOLD)
            or view.at + timedelta(seconds=reserve) >= seal.until
        ):
            raise PermissionError("Unbound or expiring custody.")

    def _advance(
        self,
        expected: Hash,
        phase: Phase,
        receipt: Hash,
        until: datetime | None,
    ) -> Snapshot:
        prior: list[Snapshot] = []

        def decide(current: Snapshot) -> Snapshot:
            if prior:
                raise PermissionError("Replayed decision.")
            prior.append(current)
            return self._next(
                current, expected=expected, phase=phase, receipt=receipt, until=until
            )

        try:
            committed = self.register.commit(self.application, decide)
            seen = self.register.read(self.application)
            (before,) = prior
            if (
                seen.key != committed.key
                or seen.at < committed.at
                or committed.at != before.at
                or seen.journal.events[-1].at != before.at
                or seen != committed.model_copy(update={"at": seen.at})
            ):
                raise Unconfirmed()
            # Re-evaluate admission with a later authoritative time. No second
            # mutation. A newly short deadline leaves the marker in force.
            proposal = self._next(
                before.model_copy(update={"at": seen.at}),
                expected=expected,
                phase=phase,
                receipt=receipt,
                until=until,
            )
            if (
                proposal.control != seen.control
                or proposal.journal.events[:-1] != seen.journal.events[:-1]
                or proposal.journal.events[-1]
                != seen.journal.events[-1].model_copy(update={"at": seen.at})
            ):
                raise Unconfirmed()
        except Exception:
            raise Unconfirmed("Grant turn not confirmed. Inspect before use.") from None
        return seen

    def record(
        self,
        expected: Hash,
        phase: Phase,
        receipt: Hash,
        *,
        until: datetime | None = None,
    ) -> Snapshot:
        """Append an observed fact, including late or uncertain outcomes."""
        if is_request(phase):
            raise PermissionError("Dispatch markers require a unique sender.")
        return self._advance(expected, phase, receipt, until)

    async def perform[T](
        self,
        expected: Hash,
        phase: Send,
        receipt: Hash,
        send: Callable[[], Awaitable[T]],
    ) -> T:
        """Only the committing caller may start the already admitted action.

        The durable marker, including a possible late sender, persists until
        explicit reconciliation. Never hold a database transaction over I/O.
        """
        if not is_request(phase):
            raise PermissionError("Invalid dispatch stage.")
        start = monotonic()
        seen = await asyncio.to_thread(self._advance, expected, phase, receipt, None)
        ticket = self.assignment.ticket
        seal = seen.control.seal
        deadline = ticket.until
        if phase != "revoking":
            rows = tuple(e for e in seen.journal.events if e.mandate == ticket.key)
            deadline = dispatch_deadline(ticket, self.review, rows)
            if seal and phase != "issuing":
                reserve = timedelta(seconds=ticket.cleanup_seconds)
                deadline = min(deadline, seal.until - reserve)
        else:
            deadline = self._cleanup_deadline(seen)
            if seal:
                deadline = min(deadline, seal.until)
        if seen.control.source_end is not None:
            reserve = timedelta(
                seconds=0 if phase == "revoking" else ticket.cleanup_seconds
            )
            deadline = min(deadline, seen.control.source_end - reserve)
        # A suspended event loop can resume long after the independent read.
        # Charge the whole wait against the observed remaining time.
        elapsed = monotonic() - start
        budget = (deadline - seen.at).total_seconds() - elapsed
        if not (elapsed >= 0 and budget > 0):
            raise Unconfirmed("Time exhausted after readback. Preserve the marker.")
        # This is a single controller handoff. The register fences control
        # changes while handing work to the sender, including scheduling lag.
        # A read followed by an unguarded callback would leave a race.
        started = False
        try:
            async with asyncio.timeout(budget):
                async with self.register.handoff(self.application) as live:
                    elapsed = monotonic() - start
                    remaining = (deadline - live.at).total_seconds() - elapsed
                    if (
                        live.at < seen.at
                        or live != seen.model_copy(update={"at": live.at})
                        or Snapshot.model_validate_json(live.model_dump_json()) != live
                        or not (elapsed >= 0 and remaining > 0)
                    ):
                        raise Unconfirmed()
                    async with asyncio.timeout(remaining):
                        if ticket.binding.feature == "image" and phase != "revoking":
                            # The session check can run on another event loop.
                            # Charge the fence and validation to the same deadline.
                            end = start + (deadline - live.at).total_seconds()
                            if monotonic() >= end:
                                raise Unconfirmed()
                            with execution_deadline(end):
                                started = True
                                return await send()
                        started = True
                        return await send()
        except Exception:
            if started:
                raise
            raise Unconfirmed("Dispatch handoff not confirmed.") from None
        raise Unconfirmed("Missing dispatch outcome.")
