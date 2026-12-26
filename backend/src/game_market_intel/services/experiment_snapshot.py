"""Read a bounded private PostgreSQL projection without disclosing originals.

Only the independently authorized backend worker may consume this material.
Snapshot verification does not grant access, create a lease or permit replay.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Self
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import RemoteStatus
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Triple
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_sequence import (
    Slice,
    State,
    Statement,
    reconstruct,
)

type Frame = tuple[str, int, int, dict[str, object], bytes | None]


class _Packet(Frozen):
    scope: Hash
    seal: Hash
    day: Hash | None
    tickets: int = Field(strict=True, ge=0, le=65)
    positions: int = Field(strict=True, ge=0, le=64 * 41)
    contacts: int = Field(strict=True, ge=0, le=64 * (23 * 31 + 18))


class _Lane(Frozen):
    head: Hash
    ticket: Ticket
    entries: int = Field(strict=True, ge=0, le=3458)


class Contact(Frozen):
    operation: UUID
    ordinal: int = Field(strict=True, ge=0, le=30)
    contact: UUID
    worker: UUID
    generation: int = Field(strict=True, gt=0)
    head: Hash
    issued: datetime
    checked: datetime | None
    received: datetime | None
    status: RemoteStatus | None
    fingerprint: Hash | None

    @property
    def pending(self) -> bool:
        return self.status in {"queued", "in_progress"}

    def verify(self) -> None:
        require_utc(self.issued)
        for stamp in (self.checked, self.received):
            if stamp is not None:
                require_utc(stamp)
        if (
            not self.contact.int
            or not self.worker.int
            or not self.operation.int
            or self.checked is not None
            and self.checked < self.issued
            or self.received is not None
            and (self.checked is None or self.received < self.checked)
            or (self.received is None) != (self.status is None)
            or (self.status is None) != (self.fingerprint is None)
        ):
            raise ValueError("Invalid contact lifecycle.")


def _entry(meta: dict[str, object], body: bytes) -> Entry:
    worker = meta["worker"]
    return Entry.model_validate(
        {
            **meta,
            "ticket": UUID(str(meta["ticket"])),
            "worker": UUID(str(worker)) if worker is not None else None,
            "recorded": datetime.fromisoformat(str(meta["recorded"])),
            "content": body,
        }
    )


def _inspect(lane: Slice, journal: Journal, events: tuple[Contact, ...]) -> None:
    """A recovered outstanding send can never be converted into another creation."""
    confirmations = {k.operation for k in lane.checks if k.reason == "confirm"}
    offset = 0
    for step in journal.steps:
        row = step.ledger
        if step.sent is None:
            continue
        if row.dispatched is None:
            raise ValueError("Missing dispatch.")
        previous: Contact | None = None
        while offset < len(events) and events[offset].operation == row.operation:
            event = events[offset]
            event.verify()
            if (
                event.head != step.sent.head
                or event.issued < step.sent.recorded
                or event.issued >= lane.ticket.deadline
                or event.issued >= row.dispatched + timedelta(seconds=240)
                or event.checked is not None
                and (
                    event.checked >= lane.ticket.deadline
                    or event.checked >= row.dispatched + timedelta(seconds=240)
                )
            ):
                raise ValueError("Foreign or late contact.")
            if previous is None:
                if (
                    event.ordinal
                    or event.worker != step.sent.worker
                    or event.generation != step.sent.generation
                    or (event.checked is not None) != (row.operation in confirmations)
                    or (event.received is not None) != (row.response is not None)
                ):
                    raise ValueError("Missing original submission.")
            elif (
                row.slot > 23
                or not previous.pending
                or previous.received is None
                or previous.ordinal + 1 != event.ordinal
                or event.generation < previous.generation
                or (event.generation == previous.generation)
                != (event.worker == previous.worker)
                or event.issued < previous.received + timedelta(seconds=2)
            ):
                raise ValueError("Unconfirmed or repeated query.")
            offset += 1
            previous = event
        if previous is None:
            raise ValueError("Missing submission.")
        if step.reply is not None and (
            step.reply.remote.status != previous.status
            or step.reply.remote.response_sha256 != previous.fingerprint
            or previous.received is None
            or step.completed is None
            or previous.received > step.completed
        ):
            raise ValueError("Terminal receipt differs.")
    if offset != len(events):
        raise ValueError("Unexpected contact.")


@dataclass(frozen=True, repr=False)
class Snapshot:
    slices: tuple[Slice, ...]
    events: tuple[Contact, ...]
    ordinary: dict[UUID, int]

    @classmethod
    def read(
        cls,
        reg: Registration,
        frames: tuple[Frame, ...],
        policy: ResearchCostPolicy,
        *,
        seal: Hash,
        budget: Hash,
        day: Hash | None,
    ) -> Self:
        if (
            not frames
            or reg.seal != seal
            or reg.budget.key != budget
            or (reg.budget.daily.receipt if reg.budget.daily else None) != day
        ):
            raise ValueError("Foreign study packet.")
        rows: dict[tuple[int, str, int], tuple[dict[str, object], bytes | None]] = {}
        for tag, num, index, metadata, body in frames:
            key = (num, tag, index)
            if (
                type(num) is not int
                or type(index) is not int
                or index < 0
                or type(metadata) is not dict
                or key in rows
                or (tag in {"packet", "entry"}) != (body is not None)
                or (body is not None and type(body) is not bytes)
            ):
                raise ValueError("Duplicate or malformed custody row.")
            rows[key] = (metadata, body)

        def take(
            num: int, tag: str, idx: int
        ) -> tuple[dict[str, object], bytes | None]:
            value = rows.pop((num, tag, idx), None)
            if value is None:
                raise ValueError("Missing custody row.")
            return value

        def extract(num: int, tag: str) -> list[tuple[int, str]]:
            return [
                (i, json.dumps(take(num, tag, i)[0], allow_nan=False))
                for n, t, i in sorted(rows)
                if (n, t) == (num, tag)
            ]

        meta, raw = take(-1, "packet", 0)
        packet = _Packet.model_validate(meta)
        n = len(reg.targets)
        if (
            raw != reg.pack()
            or packet.scope != reg.scope
            or packet.seal != seal
            or packet.day != day
            or packet.tickets > n + 1
        ):
            raise ValueError("Study identity differs.")
        linked = reg.order.rules.review_protocol in PANEL_PROTOCOLS
        if linked and (
            packet.tickets not in (2, 3)
            or (not policy.synthetic and reg.frozen is None)
        ):
            raise ValueError("Incomplete R2 transfer.")
        pointers = markers(reg) if linked else ()
        slices: list[Slice] = []
        history: list[Contact] = []
        ordinary: dict[UUID, int] = {}
        for number in range(1, packet.tickets + 1):
            lane = number if number <= n else 0
            hdr = _Lane.model_validate_json(json.dumps(take(lane, "ticket", 0)[0]))
            if hdr.ticket.lane != lane:
                raise ValueError("Lane mismatch.")
            entries = []
            for k in range(1, hdr.entries + 1):
                info, content = take(lane, "entry", k)
                if content is None:
                    raise ValueError("Absent original.")
                entries.append(_entry(info, content))
            data = extract(lane, "record")
            start = len(hdr.ticket.execution_references(reg)) + 1
            if [k for k, _ in data] != list(range(start, start + len(data))):
                raise ValueError("Non-contiguous statement.")
            records = tuple(Record.model_validate_json(row) for _, row in data)
            positions = {r.operation: k for k, r in enumerate(records, start)}
            gates = extract(lane, "check")
            visits = extract(lane, "contact")
            checks = tuple(Check.model_validate_json(row) for _, row in gates)
            events = tuple(Contact.model_validate_json(row) for _, row in visits)
            reasons = {"admit": 0, "reserve": 1, "dispatch": 2, "confirm": 3}
            if (
                len(positions) != len(records)
                or any(
                    i
                    != (
                        0
                        if c.operation is None
                        else 3 * positions.get(c.operation, -2) + reasons[c.reason]
                    )
                    for (i, _), c in zip(gates, checks, strict=True)
                )
                or any(
                    i != 31 * positions.get(v.operation, -1) + v.ordinal
                    for (i, _), v in zip(visits, events, strict=True)
                )
            ):
                raise ValueError("Unrelated position.")

            part = Slice(hdr.ticket, tuple(entries), records, hdr.head, checks)
            link = reg.continuation
            if linked and lane:
                if (
                    hdr.ticket != pointers[lane - 1]
                    or hdr.head != hdr.ticket.binding
                    or entries
                    or records
                    or checks
                    or events
                ):
                    raise ValueError("Changed or executable R2 pointer.")
                slices.append(part)
                continue
            if lane == 1 and link and link.sealed:
                marker = part.ticket
                marker.schedule(reg.order)
                if (
                    marker.ticket != link.ticket
                    or marker.binding != link.sealed.binding(reg.seal)
                    or marker.binding != part.head
                    or marker.opens != reg.order.opens
                    or marker.deadline
                    != min(
                        reg.order.closes,
                        marker.opens + timedelta(seconds=reg.order.rules.max_seconds),
                    )
                    or marker.stopped is None
                    or marker.stopped >= marker.deadline
                    or entries
                    or records
                    or checks
                    or events
                ):
                    raise ValueError("Different sealed first-lane marker.")
                # A closed pointer has no executable journal in the new study.
                # The successor authenticates the original journal separately.
                slices.append(part)
                continue
            trail = Journal.read(
                reg.order,
                part.ticket,
                part.entries,
                part.records,
                head=part.head,
                expected=reg.scope,
                policy=policy,
                registration=reg,
            )
            ordinary.update(
                reconcile(
                    reg.order,
                    reg.budget,
                    part.ticket,
                    records,
                    checks,
                    previous=tuple(r for s in slices for r in s.records)
                    if reg.continuation
                    else (),
                    seal=budget,
                    day_receipt=day,
                    registration=reg,
                )
            )
            _inspect(part, trail, events)
            slices.append(part)
            history.extend(events)
        if (
            rows
            or packet.positions != sum(len(s.records) for s in slices)
            or packet.contacts != len(history)
            or packet.contacts != len({e.contact for e in history})
        ):
            raise ValueError("Incomplete or surplus custody material.")
        return cls(tuple(slices), tuple(history), ordinary)

    def reconstruct(
        self,
        reg: Registration,
        statement: Statement,
        policy: ResearchCostPolicy,
        reviewers: Triple,
        *,
        withdrawn: bool,
        synthetic: bool = False,
    ) -> State:
        """The isolated test host opts in. Never infer mode from saved input."""
        if self.ordinary != statement.ordinary:
            raise ValueError("Different day policies.")
        return reconstruct(
            reg,
            self.slices,
            statement,
            policy,
            reviewers,
            withdrawn=withdrawn,
            synthetic=synthetic,
        )
