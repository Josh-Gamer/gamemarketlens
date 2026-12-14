"""Restricted, pre-model handover of individual acquisition groups.

The host owns the independently approved packet, storage, and turn scheduler.
A returned document is an input with its original lineage, never a new HTTP
observation or an executable SC127 permit.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_capacity import (
    Allocation,
    Capacity,
    cost,
    within,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import GROUPS
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_bridge import Worker
from .experiment_steps import Document, Result, subset, verify_checkpoint
from .experiment_transfer import Archived, Link, Window, extract

ROOT = tuple(first for first, _, _ in GROUPS if first <= 16)


class Choice(Frozen):
    slot: int = Field(strict=True, ge=1, le=16)
    protocol: Hash
    reason: Literal["reuse", "absent", "expired", "incompatible"]
    evidence: Hash
    link: Link | None


class Handover(Frozen):
    version: Literal["source-handover-v1"]
    allocation: Allocation
    ticket: UUID
    lane: int = Field(strict=True, ge=1, le=64)
    choices: tuple[Choice, ...]

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json", warnings="error"))


@dataclass(frozen=True, repr=False)
class Authority:
    """Independent host read, including current permissions and the entire ledger."""

    current: Window
    approval: Hash
    ledger: Hash
    protocols: tuple[Hash, ...]
    now: datetime


class Journal(Protocol):
    """Implement with durable compare-and-set. An unconfirmed claim stays held."""

    def authority(self) -> Authority: ...

    def archive(self, link: Link) -> Archived: ...

    def claim(self, ticket: UUID, slot: int, decision: Hash) -> bool: ...

    def record(self, ticket: UUID, slot: int, decision: Hash, origin: Hash) -> None: ...

    def recorded(self, ticket: UUID, slot: int) -> tuple[Hash, Hash] | None: ...


@dataclass(frozen=True, repr=False)
class Prepared:
    capacity: Capacity
    records: dict[int, Document]


def review(plan: Handover, journal: Journal) -> Prepared:
    """Rebuild the eligible set from original receipts on every material use."""
    live = journal.authority()
    current = live.current
    reg = current.registration
    ticket = current.ticket
    current.require(live.now, closed=False)
    if (
        plan.key != live.approval
        or Handover.model_validate_json(plan.model_dump_json()) != plan
        or plan.allocation.batch != current.batch
        or plan.ticket != ticket.ticket
        or plan.lane != ticket.lane
        or tuple(x.slot for x in plan.choices) != ROOT
        or tuple(x.protocol for x in plan.choices) != live.protocols
    ):
        raise PermissionError("Different approval or source protocol.")
    seen: set[UUID] = set()
    records: dict[int, Document] = {}
    groups: dict[Hash, set[int]] = {}
    for choice in plan.choices:
        link = choice.link
        reuse = choice.reason == "reuse"
        if reuse != (link is not None) or choice.evidence == "0" * 64:
            raise ValueError("Missing source decision.")
        if link is None:
            continue
        old = journal.archive(link)
        closure = old.closure
        if (
            link.slot != choice.slot
            or closure not in plan.allocation.recovery.history
            or closure.readback != link.closing
        ):
            raise ValueError("Unrelated source checkpoint.")
        records[link.slot] = extract(
            old,
            current,
            link,
            expected=choice.evidence,
            protocol=choice.protocol,
            now=live.now,
        )
        slots = groups.setdefault(link.closing, set())
        slots.add(link.slot)
        permits = {r.permit for r in subset(old.attempts, link.slot).receipts}
        if (
            seen & permits
            or len(slots) > closure.retained
            or not within(cost(slots), closure.usage)
        ):
            raise ValueError("Duplicate or unaccounted permit.")
        seen.update(permits)
    eligible: dict[str, set[int]] = {t.key: set() for t in reg.targets}
    eligible[reg.targets[plan.lane - 1].key].update(records)
    capacity = plan.allocation.budget(reg, ledger=live.ledger, eligible=eligible)
    return Prepared(capacity, records)


def resume[T: Result](
    plan: Handover,
    journal: Journal,
    slot: int,
    expected: type[T],
    *,
    collect: Callable[[], None],
    read: Callable[[], tuple[Worker, bytes]],
    verify: Callable[[Document], None],
) -> T:
    """Collect only a reviewed gap. Recover a lost confirmation by readback only.

    The normal collector still owns issuance, fencing, cost and confirmation.
    The host checks each value against the current identity and dependencies
    before any result leaves custody. No provider response is copied here.
    """
    if slot not in ROOT or type(slot) is not int:
        raise ValueError("Unscheduled slot.")
    prepared = review(plan, journal)
    key = plan.key
    ticket = plan.ticket
    for earlier in ROOT[: ROOT.index(slot)]:
        prior = journal.recorded(ticket, earlier)
        if prior is None or prior[0] != key:
            raise ValueError("Missing predecessor.")
    saved = journal.recorded(ticket, slot)
    if saved is None:
        if not journal.claim(ticket, slot, key):
            raise ValueError("Pending or unknown operation.")
        if slot not in prepared.records:
            review(plan, journal)
            collect()
    elif saved[0] != key:
        raise ValueError("Different handover.")
    latest = review(plan, journal)
    linked = latest.records.get(slot)
    if linked is None:
        worker, raw = read()
        live = journal.authority()
        if (
            worker.ticket != live.current.ticket
            or worker.bridge.registration != live.current.registration
            or worker.lease.head != worker.ticket.binding
            or len(raw) > 4194304
            or not raw
        ):
            raise ValueError("Unrelated readback.")
        doc = Document.model_validate_json(raw)
        if doc.pack() != raw:
            raise ValueError("Noncanonical result.")
        verify_checkpoint(worker, doc, worker.trace(), live.now)
    else:
        doc = linked
    if doc.slot != slot or not isinstance(doc.data, expected):
        raise ValueError("Wrong recovery result.")
    verify(doc)
    evidence = digest([key, slot, doc.context, doc.receipts])
    if saved is None:
        try:
            journal.record(ticket, slot, key, evidence)
        except (ConnectionError, TimeoutError):
            pass
    if journal.recorded(ticket, slot) != (key, evidence):
        raise ValueError("Unconfirmed handover.")
    review(plan, journal)
    return doc.data
