"""Recover only committed, policy-bound projections of complete source turns."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.models import IdentityResolveData
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
    contacts,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    LAST,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Call,
    Trace,
    group,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.sources.itad_projection import ItadSnapshot

type Result = (
    IdentityResolveData
    | ItadSnapshot
    | Projected
    | RetainedCompetitiveProfile
    | HistorySnapshot
)


class Document(Frozen):
    version: Literal["paired-source-step-v1"] = "paired-source-step-v1"
    ticket: UUID
    sample: UUID
    prior: Hash
    slot: int = Field(strict=True, ge=1, le=LAST)
    binding: Hash
    receipts: Hash
    captured: datetime
    data: Result = Field(repr=False)
    context: Hash

    def pack(self) -> bytes:
        body = self.model_dump_json(warnings="error").encode()
        if not 0 < len(body) <= 4194304:
            raise ValueError("Unexpected source checkpoint size.")
        return body


def _members(first: int) -> tuple[Call, ...]:
    if type(first) is int and 1 <= first <= len(CALLS):
        return CALLS[first - 1 : group(CALLS[first - 1])[1]]
    for start, end, _ in TURNS:
        if start == first:
            return contacts(tuple(range(first, end + 1)))
    raise JointStop("identity_conflict")


def subset(trace: Trace, *starts: int) -> Trace:
    calls = {call for n in starts for call in _members(n)}
    return trace.model_copy(
        update={"receipts": tuple(r for r in trace.receipts if r.call in calls)}
    )


def verify_checkpoint(w: Worker, doc: Document, trace: Trace, at: datetime) -> None:
    verify_captured(w, doc, trace, at, w.lease.head)


def verify_captured(
    w: Worker, doc: Document, trace: Trace, at: datetime, prior: Hash
) -> None:
    """Shared checks at a live or independently sealed acquisition time."""
    if w.ticket.stopped is not None:
        raise JointStop("identity_conflict")
    verify_at(w.bridge.registration, w.ticket, doc, trace, at, prior)


def verify_at(
    reg: Registration,
    ticket: Ticket,
    doc: Document,
    trace: Trace,
    at: datetime,
    prior: Hash,
) -> None:
    """Verify only original provenance and time. This grants no right to read."""
    if not 1 <= ticket.lane <= len(reg.targets):
        raise JointStop("identity_conflict")
    target = reg.targets[ticket.lane - 1]
    if reg.continuation:
        first = doc.slot
        last, _ = turn(reg.continuation.paths[ticket.lane - 1], first)
    elif doc.slot <= len(CALLS):
        start_call = CALLS[doc.slot - 1]
        first, last, _ = group(start_call)
    else:
        raise JointStop("identity_conflict")
    require_utc(doc.captured)
    require_utc(at)
    if (
        doc.slot != first
        or doc.ticket != ticket.ticket
        or doc.prior != prior
        or (ticket.stopped is not None and at > ticket.stopped)
        or not ticket.opens <= doc.captured <= at < ticket.deadline
        or trace.sample != doc.sample
        or doc.sample != target.sample
        or trace.owner != reg.order.owner
        or trace.study != reg.order.rules.study
        or trace.approval != reg.order.approval
        or doc.context != _digest(reg, ticket, doc)
    ):
        raise JointStop("identity_conflict")
    evidence = subset(trace, first)
    evidence.compare(
        _members(first),
        expected=doc.receipts,
        bindings=(doc.binding,) * (last - first + 1),
        seen=set(),
        start=ticket.opens,
        end=doc.captured,
    )
    limit = timedelta(seconds=reg.acquisition_seconds)
    if at >= min(r.issued for r in trace.receipts) + limit:
        raise JointStop("deadline")


def _context(w: Worker, doc: Document) -> str:
    return _digest(w.bridge.registration, w.ticket, doc)


def _digest(reg: Registration, ticket: Ticket, doc: Document) -> str:
    return digest(
        [
            reg.seal,
            reg.targets[ticket.lane - 1].key,
            doc.model_dump(mode="json", exclude={"context"}, warnings="error"),
        ]
    )


@dataclass(repr=False)
class Steps:
    """One command only. A successor must reload with its own fenced lease."""

    prior: str = ""
    pending: set[int] = field(default_factory=set)
    visited: set[int] = field(default_factory=set)
    last: datetime | None = None

    def start(self, w: Worker, head: str, *, strategy: bool) -> float:
        if self.prior == head or not w.ticket.lane or head != w.lease.head:
            raise JointStop("dispatch_unknown")
        self.prior = head
        self.visited.clear()
        self.last = None
        trace = w.trace(strategy=strategy)
        native = w.bridge.registration.continuation
        if native:
            path = w.bridge.registration.effective_path(w.ticket.lane)
            if (
                strategy
                and w.ticket.lane == 2
                and w.bridge.registration.comparison is not None
                and trace.receipts
                and tuple(row.call for row in trace.receipts) != contacts(path)
            ):
                # SC153 has a single review turn. Even three valid pages
                # cannot represent its complete independently saved result.
                raise JointStop("dispatch_unknown")
            starts = {
                call: start
                for start, _, _ in TURNS
                if start in path and strategy == (start >= HISTORY)
                for call in _members(start)
            }
            if any(r.call not in starts for r in trace.receipts):
                raise JointStop("identity_conflict")
            self.pending = {starts[r.call] for r in trace.receipts}
        else:
            self.pending = {group(r.call)[0] for r in trace.receipts}
        seconds = w.bridge.registration.acquisition_seconds
        if not self.pending:
            return seconds
        if any(not r.confirmed for r in trace.receipts):
            raise JointStop("dispatch_unknown")
        elapsed = (
            w.bridge.clock() - min(r.issued for r in trace.receipts)
        ).total_seconds()
        if not 0 <= elapsed < seconds:
            raise JointStop("deadline")
        return seconds - elapsed

    def reuse(self, first: int) -> bool:
        if first in self.visited or (self.pending and first not in self.pending):
            raise JointStop("dispatch_unknown")
        self.visited.add(first)
        return first in self.pending

    def confirm[T: Result](
        self,
        w: Worker,
        first: int,
        proof: str,
        expected: type[T],
        value: T | None,
        check: Callable[[], None],
    ) -> T:
        """Each apply opens an independent unit of work. Never repeat a write."""
        check()
        args = (*w.args(self.prior), first, proof)
        trace = w.trace(strategy=16 < first <= len(CALLS) or first >= HISTORY)
        encoded = None
        if value is not None:
            if first in self.pending or type(value) is not expected:
                raise JointStop("identity_conflict")
            doc = Document(
                ticket=w.ticket.ticket,
                sample=trace.sample,
                prior=self.prior,
                slot=first,
                binding=proof,
                receipts=subset(trace, first).key,
                captured=w.bridge.clock(),
                data=value,
                context="0" * 64,
            )
            doc = doc.model_copy(update={"context": _context(w, doc)})
            verify_checkpoint(w, doc, trace, w.bridge.clock())
            encoded = doc.pack()
            if Document.model_validate_json(encoded) != doc:
                raise JointStop("internal_contract")
            check()
            try:
                saved = w.bridge.apply("source_save", *args, encoded)
            except (ConnectionError, TimeoutError, DBAPIError) as exc:
                if isinstance(exc, DBAPIError) and not exc.connection_invalidated:
                    raise
                # Unknown outcome. Only a byte-identical independent read can
                # establish success. Never retry the insert or the provider.
                check()
                raw = w.bridge.apply("source_read", *args)
                if type(raw) is not bytes or raw != encoded:
                    raise JointStop("dispatch_unknown") from None
            else:
                if saved != sha256(encoded).digest():
                    raise JointStop("dispatch_unknown")
                raw = w.bridge.apply("source_read", *args)
        else:
            if first not in self.pending:
                raise JointStop("dispatch_unknown")
            raw = w.bridge.apply("source_read", *args)
        check()
        if type(raw) is not bytes or not 0 < len(raw) <= 4194304:
            raise JointStop("dispatch_unknown")
        stored = Document.model_validate_json(raw)
        if (
            stored.slot != first
            or stored.binding != proof
            or not isinstance(stored.data, expected)
            or raw != stored.pack()
            or (encoded is not None and raw != encoded)
        ):
            raise JointStop("identity_conflict")
        verify_checkpoint(w, stored, trace, w.bridge.clock())
        self.pending.discard(first)
        self.last = stored.captured
        return stored.data

    def finished(self) -> datetime:
        if self.pending or self.last is None:
            raise JointStop("dispatch_unknown")
        return self.last
