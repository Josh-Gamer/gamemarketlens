"""Metadata-only continuity of the inherited English cell for preview position 0.

A restricted reader must supply the complete closed rows and separately bound
anchors from the same locked snapshot. It checks the plans, owners, ordered
games, markers, withdrawal, ledgers and book entries before projecting counts.
Never populate an anchor from a journal under test. A successful projection
excludes three positions from sizing only. It cannot verify a vote or grant
access to a packet, dispatch, charge or execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid5

from pydantic import AfterValidator, ConfigDict, Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CITATION_FEE,
    ORDERED_FEES,
)
from game_market_intel.research_reports.strategy_contract import Hash


def _pin(value: str) -> str:
    if value == "0" * 64:
        raise ValueError("Empty lineage digest.")
    return value


type Pin = Annotated[Hash, AfterValidator(_pin)]
type Count = Annotated[int, Field(ge=0)]


class _Metadata(Frozen):
    model_config = ConfigDict(revalidate_instances="always", hide_input_in_errors=True)

    def __repr_args__(self) -> tuple[()]:
        return ()


class Entry(_Metadata):
    """Only the metadata fields of the paired-entry-v1 digest."""

    ticket: UUID
    seq: int = Field(ge=1, le=16)
    kind: Literal["panel", "skip", "request", "dispatch", "response"]
    position: Count
    prior: Pin
    evidence: Pin
    checksum: Pin
    head: Pin
    worker: UUID | None
    generation: int | None = Field(ge=1)

    def computed_head(self) -> str:
        # Same encoding as experiment_journal.Entry, without a content field.
        stamp = (
            f"paired-entry-v1/{self.ticket}/{self.seq}/{self.prior}/{self.kind}/"
            f"{self.position}/{self.evidence}/{self.checksum}/"
            f"{self.worker or '-'}/{self.generation or '-'}"
        )
        return sha256(stamp.encode("ascii")).hexdigest()


class Position(_Metadata):
    position: int = Field(ge=1, le=5)
    slot: int
    sample: UUID
    operation: UUID
    pin: Pin
    request: Pin | None
    state: Literal["skipped", "answered", "invalid"] | None
    consumed: Count | None
    evidence: Pin | None
    holds: Count
    contacts: Count
    postings: Count
    risk_checks: Count


class _Plan(_Metadata):
    singleton: int = Field(ge=3, le=11)
    owner: UUID
    old_study: UUID
    old_task: UUID
    ledger_pin: Pin
    study: UUID
    ticket: UUID
    seal: Pin
    binding: Pin
    sample: UUID
    withdrawn: datetime
    decision: Pin


class Anchor(_Plan):
    """Stopped plan, first sample and independent historical receipt.

    Preview 1 pins the R4 decision and unstarted plan 4. Preview 2 pins the
    closed R5 exclusion. Compare the latter against the non-content excluded-v6
    projection. For 6 and 8..11 use isolation rows 2..6 and their dispatch
    heads. Preview 4 binds the unstarted lease in between. A settled tip must
    be independently recovered from the closed operation and journal metadata.
    """

    tip: Pin | None


class Panel(_Plan):
    protocol_hash: Pin
    opened: datetime
    lease_fence: int | None = Field(ge=1)
    checkpoint: Pin | None
    positions: tuple[Position, ...] = Field(max_length=5)
    entries: tuple[Entry, ...] = Field(max_length=16)


@dataclass(frozen=True, slots=True)
class Exclusion:
    excluded: tuple[int, ...] = field(default=(1, 2, 3), init=False)
    original_seals_reverified: bool = field(default=False, init=False)
    new_cost: int = field(default=0, init=False)
    authorized: bool = field(default=False, init=False)


def _check_journal(panel: Panel, anchor: Anchor) -> None:
    previous = panel.binding
    fence = 0
    workers: dict[UUID, int] = {}
    for number, entry in enumerate(panel.entries, 1):
        if (
            entry.ticket != panel.ticket
            or entry.seq != number
            or entry.prior != previous
            or entry.computed_head() != entry.head
        ):
            raise ValueError("Broken preview journal.")
        previous = entry.head
        worker, generation = entry.worker, entry.generation
        if entry.kind == "response":
            if worker is not None or generation is not None:
                raise ValueError("Unexpected reply attribution.")
        elif (
            worker is None
            or not worker.int
            or generation is None
            or generation < fence
            or (generation == fence and worker not in workers)
            or workers.setdefault(worker, generation) != generation
        ):
            raise ValueError("Invalid preview journal fence.")
        else:
            fence = generation
    start = panel.entries[0]
    if (
        (start.kind, start.position, start.evidence) != ("panel", 0, panel.binding)
        or start.head != panel.checkpoint
        or panel.lease_fence is None
        or panel.lease_fence < fence
        or (panel.singleton > 5 and panel.lease_fence != fence)
        or previous != anchor.tip
    ):
        raise ValueError("Unbound preview journal.")


def _check_skip(row: Position, skip: Entry) -> None:
    if (
        row.state != "skipped"
        or row.request is not None
        or row.consumed != 0
        or row.evidence != row.pin
        or any((row.holds, row.contacts, row.postings, row.risk_checks))
        or skip.kind != "skip"
        or skip.position != row.position
        or skip.evidence != row.pin
        or skip.checksum != sha256(row.pin.encode("ascii")).hexdigest()
    ):
        raise ValueError("Missing or charged inherited reference.")


def _check_call(row: Position, steps: tuple[Entry, ...], singleton: int) -> None:
    requested, sent, *replies = steps
    if (
        row.request is None
        or requested.kind != "request"
        or sent.kind != "dispatch"
        or requested.position != row.position
        or sent.position != row.position
        or requested.evidence != row.pin
        or sent.evidence != row.pin
        or requested.checksum != row.request
        or sent.checksum
        != sha256(row.operation.bytes + bytes.fromhex(row.request)).hexdigest()
        or (row.holds, row.contacts, row.risk_checks) != (1, 1, 3)
    ):
        raise ValueError("Changed historical dispatch.")
    if singleton > 5:
        if (
            replies
            or row.state is not None
            or row.consumed is not None
            or row.evidence is not None
            or row.postings != 1
        ):
            raise ValueError("Different unresolved operation.")
        return
    answered = singleton == 3 and row.position < 5
    fee = ORDERED_FEES[row.position - 1] if singleton == 3 else CITATION_FEE
    if (
        len(replies) != 1
        or row.state != ("answered" if answered else "invalid")
        or row.consumed != fee
        or row.postings != 2
        or replies[0].kind != "response"
        or replies[0].position != row.position
        or replies[0].evidence != row.evidence
        or replies[0].checksum != row.evidence
    ):
        raise ValueError("Changed original result.")


def _check_panel(panel: Panel, anchor: Anchor) -> None:
    n = panel.singleton
    protocol = ORDERED if n == 3 else CITATION if n in (4, 5) else CHOICE
    if panel.protocol_hash != protocol:
        raise ValueError("Wrong historical protocol.")
    if n in (4, 7):
        if (
            panel.entries
            or panel.positions
            or panel.checkpoint is not None
            or anchor.tip is not None
            or panel.lease_fence != (None if n == 4 else 1)
        ):
            raise ValueError("Changed unstarted plan.")
        return
    if len(panel.positions) != (5 if n == 3 else 4) or len(panel.entries) != (
        16 if n == 3 else 7 if n == 5 else 6
    ):
        raise ValueError("Incomplete preview history.")
    _check_journal(panel, anchor)
    for i, row in enumerate(panel.positions, 1):
        if (
            row.position != i
            or row.slot != 23 + i
            or row.sample != panel.sample
            or row.operation != uuid5(panel.ticket, f"blind-v1/{i}")
        ):
            raise ValueError("Foreign preview position.")
        if n == 3:
            _check_call(row, panel.entries[3 * i - 2 : 3 * i + 1], n)
        elif i <= 3:
            _check_skip(row, panel.entries[i])
        else:
            _check_call(row, panel.entries[4:], n)


def _proofs(panel: Panel) -> tuple[str, ...]:
    proofs: list[str] = []
    for row in panel.positions:
        proofs.append(row.pin)
        if row.request is not None:
            proofs.append(row.request)
            if row.evidence is not None:
                proofs.append(row.evidence)
    return tuple(proofs)


def verify_lineage(
    history: tuple[Panel, ...], anchors: tuple[Anchor, ...]
) -> Exclusion:
    """Verify the historical prefix in order, without reconstructing R4 seals."""
    if (
        type(history) is not tuple
        or type(anchors) is not tuple
        or len(history) != 9
        or len(anchors) != 9
    ):
        raise ValueError("Incomplete preview lineage.")
    origin = Anchor.model_validate(anchors[0])
    ids = {origin.owner, origin.old_study, origin.old_task}
    if len(ids) != 3 or any(not key.int for key in ids):
        raise ValueError("Invalid historical origin.")
    samples: set[UUID] = set()
    started_samples: set[UUID] = set()
    pins = {origin.ledger_pin}
    previous: Panel | None = None
    for n, (raw, proof) in enumerate(zip(history, anchors, strict=True), 3):
        panel = Panel.model_validate(raw)
        anchor = Anchor.model_validate(proof)
        require_utc(panel.opened)
        require_utc(panel.withdrawn)
        require_utc(anchor.withdrawn)
        if (
            panel.singleton != n
            or panel.owner != origin.owner
            or panel.old_study != origin.old_study
            or panel.old_task != origin.old_task
            or panel.ledger_pin != origin.ledger_pin
            or panel.opened > panel.withdrawn
            or (previous is not None and previous.withdrawn > panel.opened)
            or any(getattr(panel, k) != getattr(anchor, k) for k in _Plan.model_fields)
        ):
            raise ValueError("Foreign or unordered preview plan.")
        if previous is not None and n in (4, 7):
            expected = previous.decision
            if n == 7:
                value = (
                    f"gml-panel-unstarted-v1:{panel.seal}:{panel.binding}:{expected}"
                )
                expected = sha256(value.encode("ascii")).hexdigest()
            if panel.decision != expected:
                raise ValueError("Changed unstarted plan link.")
        _check_panel(panel, anchor)
        for key in (panel.study, panel.ticket, *(p.operation for p in panel.positions)):
            if not key.int or key in ids or key in samples:
                raise ValueError("Repeated preview identity.")
            ids.add(key)
        if not panel.sample.int or panel.sample in ids:
            raise ValueError("Foreign preview sample.")
        samples.add(panel.sample)
        if panel.positions:
            if panel.sample in started_samples:
                raise ValueError("Repeated started preview sample.")
            started_samples.add(panel.sample)
        if n != 4:
            if panel.decision in pins:
                raise ValueError("Repeated preview decision.")
            pins.add(panel.decision)
        for pin in (panel.seal, panel.binding, *_proofs(panel)):
            if pin in pins:
                raise ValueError("Repeated preview binding or reference.")
            pins.add(pin)
        previous = panel
    return Exclusion()
