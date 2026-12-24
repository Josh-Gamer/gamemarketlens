"""Drive one trigger from the independent scheduler, without business transport.

The event source owns the existing job and a scoped result channel. A
business outcome must be independently available before it can be checked.
An audit is never an instruction to issue a request or to repeat a job.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled

from .bff_standing_audit import AUDITED, AuditReceipt, AuditTarget, Result, audit
from .bff_standing_watch import Progress, Transaction, Watch, Work

_RECEIPT = TypeAdapter(AuditReceipt)


@dataclass(frozen=True, repr=False)
class Outcome:
    """Scoped projection from the original task, never a provider response."""

    parent: UUID
    game: int | None
    projection: Result


@dataclass(frozen=True, repr=False)
class Checked:
    """Verified accounting, including stopped scopes. Carries no grant."""

    progress: Progress
    receipt: AuditReceipt
    marker: str
    parent: UUID
    game: int | None

    @property
    def seal(self) -> str:
        event = _RECEIPT.dump_python(self.receipt, mode="json", warnings="error")
        # Preserve earlier commitments that predate client and preview proofs.
        if self.receipt.preview is None:
            del event["preview"]
        if self.receipt.selection is None:
            del event["selection"]
        for flag in ("stopped", "withdrawn"):
            del event[flag]
        return digest(
            ["operator-audit-v1", self.marker, str(self.parent), self.game, event]
        )

    def matches(self, following: Work) -> bool:
        """Necessary predecessor for the next offer, not sufficient authority."""
        t = following.trigger
        return (
            not self.receipt.withdrawn
            and not self.receipt.stopped
            and self.receipt.request == t.predecessor
            and self.receipt.proof == t.proof
            and self.receipt.closed == t.previous_closed
            and self.progress.ledger == t.before
        )


@dataclass(frozen=True, repr=False)
class Pending:
    phase: Literal["offered", "settling", "awaiting-result", "stopped"]
    progress: Progress


@dataclass(frozen=True, repr=False)
class Monitor:
    """Called on queue, independent journal or result events and after restart.

    The Owner factory authenticates on each read, checks the current audit
    authority and target and always rolls back. This is distinct from the
    short business lease and from the Operator's registration permission.
    """

    watch: Watch
    owner: Transaction
    result: Callable[[Work], Outcome | None]

    def inspect(self, work: Work, progress: Progress, value: Outcome) -> Checked:
        """Reconcile the current head and Owner receipt without creating a seal."""
        b = self.watch.binding
        t = work.trigger
        if (
            t.lane not in AUDITED
            or work.parent is not None
            and work.parent != value.parent
            or (value.game is None) != (t.lane == "name")
            or value.game is not None
            and (type(value.game) is not int or value.game <= 0)
        ):
            raise Unsettled()
        target = AuditTarget(
            b.owner,
            b.trial,
            b.application,
            b.origin,
            b.build,
            b.window,
            b.cycle,
            work.item.ordinal,
            work.observation,
            t.intent,
            t.predecessor,
            t.proof,
            value.parent,
            value.game,
            selection=t.lane == "identity",
            prepared=t.lane == "prepared",
        )
        view = self._cut(progress)
        with self.owner() as conn:
            receipt = audit(conn, target, summary=view, result=value.projection)
        # Do not publish the old head if the operator or a competing
        # controller moved the ledger during the audit.
        self._cut(progress)
        if b.requires_client(t.lane) and not receipt.client_receipt:
            raise Unsettled()
        return Checked(progress, receipt, work.proof(b), value.parent, value.game)

    def _verify(self, work: Work, progress: Progress, value: Outcome) -> Checked:
        checked = self.inspect(work, progress, value)
        path = self.watch.directory / (work.key + ".settled")
        raw = checked.seal.encode("ascii")
        try:
            with path.open("xb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
        except FileExistsError:
            pass
        if path.read_bytes() != raw:
            raise Unsettled()
        return checked

    def _cut(self, progress: Progress) -> Interval:
        with self.watch.reader() as conn:
            now = self.watch.binding.read(conn)
        if now.commitment != progress.ledger:
            raise Unsettled()
        return now

    def advance(self, work: Work, previous: Checked | None = None) -> Pending | Checked:
        """Start at most one observation. Never dispatch, repair or poll in a loop."""
        try:
            if work.trigger.lane not in AUDITED:
                raise Unsettled()
            # Each later offer depends on a verified prior result. Restart
            # reconciliation of an existing slot stays available after closure.
            if (
                work.item.ordinal > 1
                and not (self.watch.directory / (work.key + ".offer")).exists()
            ):
                if (
                    previous is None
                    or previous.receipt.ordinal != work.item.ordinal - 1
                    or not previous.matches(work)
                    or self.watch.binding.requires_client(previous.receipt.lane)
                    and not previous.receipt.client_receipt
                ):
                    raise Unsettled()
                key = Work.slot(
                    work.item.window.permission,
                    previous.receipt.ordinal,
                    previous.parent if self.watch.binding.intake is not None else None,
                )
                if (
                    self.watch.directory / (key + ".settled")
                ).read_bytes() != previous.seal.encode("ascii"):
                    raise Unsettled()
            progress = self.watch.advance(work)
            if progress.state != "verify":
                return Pending(progress.state, progress)
            value = self.result(work)
            if value is None:
                return Pending("awaiting-result", progress)
            return self._verify(work, progress, value)
        except Exception:
            pass
        raise Unsettled()
