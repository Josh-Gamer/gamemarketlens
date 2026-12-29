"""Metadata-only continuity of the inherited English cell for preview position 0.

The restricted reader supplies closed rows and independent anchors from one
locked snapshot. Only the unstarted fourth enrollment may instead use the
original protected ticket and corroborating FourthEvidence. The reader checks
the plans, owners, ordered games, markers, withdrawals, ledgers and book entries.
Never populate an anchor from a journal under test. A successful projection
excludes three positions from sizing only. It cannot verify a vote or grant
access to a packet, dispatch, charge or execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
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
    CITATION_LIMIT,
    CITATION_TOTAL,
    ORDERED_FEES,
    R2_LIMIT,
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
    fourth_binding_reverified: bool = field(default=False, init=False)
    new_cost: int = field(default=0, init=False)
    authorized: bool = field(default=False, init=False)


def _utc(value: datetime) -> datetime:
    require_utc(value)
    return value


type Stamp = Annotated[datetime, AfterValidator(_utc)]
type Version = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]


class Enrollment(_Metadata):
    """evaluation_panel_r2 for the withdrawn registration and its successor."""

    singleton: int
    owner_id: UUID
    old_study: UUID
    old_task: UUID
    ledger_pin: Pin
    study: UUID
    ticket: UUID
    seal: Pin
    protocol_hash: Pin
    release: Version
    history_pin: Pin
    projection_pin: Pin
    approval: Pin
    deadline: Stamp
    research_paid: Count


class FourthPlan(_Metadata):
    study: UUID
    owner_id: UUID
    trial_id: UUID
    seal: Pin
    deadline: Stamp
    withdrawn: Stamp


class FourthRoster(_Metadata):
    study: UUID
    owner_id: UUID
    trial_id: UUID
    approval: Pin
    samples: tuple[UUID, UUID]
    review: Count
    opens: Stamp
    deadline: Stamp
    stopped: Stamp


class FourthMarkers(_Metadata):
    study: UUID
    first_ticket: UUID
    second_ticket: UUID
    installed: Stamp


class ClosedTicket(_Metadata):
    study: UUID
    ticket: UUID
    lane: int
    binding: Pin
    opens: Stamp
    deadline: Stamp
    stopped: Stamp


class FourthDecision(_Metadata):
    study: UUID
    request_id: UUID
    lane: int
    decided: Stamp


class FourthQueue(_Metadata):
    operation_id: UUID
    owner_user_id: UUID
    kind: str
    state: str
    created_at: Stamp
    deadline: Stamp
    finished_at: Stamp


class FourthAdmission(_Metadata):
    ticket: UUID
    operation: UUID | None
    reason: str
    exposure: Count
    checked: Stamp


class FourthCounts(_Metadata):
    """Unfiltered study totals over all lanes, except global binding_uses."""

    study: UUID
    binding_uses: Count
    tickets: Count
    risk_checks: Count
    starts: Count
    leases: Count
    entries: Count
    positions: Count
    holds: Count
    contacts: Count
    results: Count
    postings: Count


class FirstPreview(_Metadata):
    """The permanent non-executable SC166 preview, not a current permission."""

    singleton: int
    owner_id: UUID
    study: UUID
    ticket: UUID
    seal: Pin
    release: Version
    history_pin: Pin
    projection_pin: Pin
    ledger_pin: Pin
    old_seal: Pin
    decision: Pin
    born: Stamp
    cutoff: Stamp


class FourthEvidence(_Metadata):
    """Position zero only. Read each record separately in the locked snapshot.

    registration.binding is the protected original value from evaluation_tickets.
    No other row independently attests it. Never turn it into an Anchor.
    """

    enrollment: Enrollment
    plan: FourthPlan
    roster: FourthRoster
    markers: FourthMarkers
    pointers: tuple[ClosedTicket, ClosedTicket]
    registration: ClosedTicket
    permit: FourthDecision
    stop: FourthDecision
    queue: FourthQueue
    admit: FourthAdmission
    counts: FourthCounts
    preview: FirstPreview
    successor: Enrollment
    successor_roster: FourthRoster


def _check_journal(panel: Panel, tip: str | None) -> None:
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
        or previous != tip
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


def _check_panel(panel: Panel, tip: str | None) -> None:
    n = panel.singleton
    protocol = ORDERED if n == 3 else CITATION if n in (4, 5) else CHOICE
    if panel.protocol_hash != protocol:
        raise ValueError("Wrong historical protocol.")
    if n in (4, 7):
        if (
            panel.entries
            or panel.positions
            or panel.checkpoint is not None
            or tip is not None
            or panel.lease_fence != (None if n == 4 else 1)
        ):
            raise ValueError("Changed unstarted plan.")
        return
    if len(panel.positions) != (5 if n == 3 else 4) or len(panel.entries) != (
        16 if n == 3 else 7 if n == 5 else 6
    ):
        raise ValueError("Incomplete preview history.")
    _check_journal(panel, tip)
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


def _check_fourth_plan(panel: Panel, proof: FourthEvidence, origin: Anchor) -> None:
    plan, roster, ticket = proof.plan, proof.roster, proof.registration
    old = proof.enrollment
    if (
        plan.study != panel.study
        or plan.owner_id != panel.owner
        or plan.seal != panel.seal
        or plan.withdrawn != panel.withdrawn
        or not plan.trial_id.int
        or roster.study != panel.study
        or roster.owner_id != panel.owner
        or roster.trial_id != plan.trial_id
        or roster.approval != old.approval
        or roster.stopped != plan.withdrawn
        or roster.deadline != plan.deadline
        or roster.deadline != old.deadline
        or not origin.withdrawn <= roster.opens <= panel.opened < roster.deadline
        or roster.deadline - roster.opens > timedelta(hours=3)
        or roster.samples[0] != panel.sample
        or roster.samples[0] == roster.samples[1]
        or not roster.samples[1].int
        or roster.review != R2_LIMIT
    ):
        raise ValueError("Different fourth plan or roster.")
    if (
        ticket.study != panel.study
        or ticket.ticket != panel.ticket
        or ticket.lane != 0
        or ticket.binding != panel.binding
        or proof.counts.binding_uses != 1
        or ticket.opens != panel.opened
        or ticket.stopped != panel.withdrawn
        or not ticket.opens < ticket.deadline <= roster.deadline
    ):
        raise ValueError("Different fourth registration.")


def _check_fourth_markers(proof: FourthEvidence) -> None:
    old, roster, markers = proof.enrollment, proof.roster, proof.markers
    first, second = proof.pointers

    def pin(label: str) -> str:
        value = f"sealed-panel-r5:{old.seal}:{label}"
        return sha256(value.encode("ascii")).hexdigest()

    if (
        markers.study != old.study
        or markers.first_ticket != first.ticket
        or markers.second_ticket != second.ticket
        or second.ticket != UUID(hex=pin("ticket")[:32])
        or not first.ticket.int
        or not second.ticket.int
        or len({first.ticket, second.ticket, old.ticket}) != 3
        or first.deadline != second.deadline
        or not roster.opens <= markers.installed < first.deadline <= roster.deadline
    ):
        raise ValueError("Different fourth markers.")
    for lane, ticket, label in ((1, first, "first"), (2, second, "second")):
        if (
            ticket.study != old.study
            or ticket.lane != lane
            or ticket.opens != roster.opens
            or ticket.stopped != roster.opens
            or ticket.binding != pin(label)
            or ticket.binding == proof.registration.binding
        ):
            raise ValueError("Different fourth pointer.")


def _check_fourth_activity(proof: FourthEvidence) -> None:
    ticket, permit, stop = proof.registration, proof.permit, proof.stop
    admit, queue, counts = proof.admit, proof.queue, proof.counts
    if (
        permit.study != ticket.study
        or permit.lane != 0
        or not proof.markers.installed <= permit.decided <= ticket.opens
        or stop.study != ticket.study
        or stop.lane != -2
        or stop.decided != ticket.stopped
        or not permit.request_id.int
        or not stop.request_id.int
        or permit.request_id == stop.request_id
        or admit.ticket != ticket.ticket
        or admit.reason != "admit"
        or admit.operation is not None
        or admit.exposure != proof.roster.review
        or not ticket.opens <= admit.checked < ticket.deadline
    ):
        raise ValueError("Different fourth admission or withdrawal.")
    if (
        queue.operation_id != ticket.ticket
        or queue.owner_user_id != proof.plan.owner_id
        or queue.kind != "experiment"
        or queue.state != "cancelled"
        or queue.deadline != ticket.deadline
        or queue.finished_at != ticket.stopped
        or not admit.checked <= queue.created_at <= queue.finished_at
        or queue.created_at >= ticket.deadline
    ):
        raise ValueError("Different fourth queue cancellation.")
    if (
        counts.study != ticket.study
        or counts.tickets != 3
        or counts.risk_checks != 1
        or counts.starts
        or counts.leases
        or counts.entries
        or counts.positions
        or counts.holds
        or counts.contacts
        or counts.results
        or counts.postings
    ):
        raise ValueError("Unexpected fourth activity.")


def _check_fourth_preview(
    panel: Panel, proof: FourthEvidence, origin: Anchor, successor: Panel
) -> None:
    old, new, pin = proof.enrollment, proof.successor, proof.preview
    for record, expected in ((old, panel), (new, successor)):
        if (
            record.singleton != expected.singleton
            or record.owner_id != expected.owner
            or record.old_study != expected.old_study
            or record.old_task != expected.old_task
            or record.ledger_pin != expected.ledger_pin
            or record.study != expected.study
            or record.ticket != expected.ticket
            or record.seal != expected.seal
            or record.protocol_hash != CITATION
            or record.release == "0" * 40
            or record.research_paid != CITATION_TOTAL - CITATION_LIMIT
            or expected.opened >= record.deadline
        ):
            raise ValueError("Different fourth or successor enrollment.")
    # SC166 bounds preview creation by the fifth roster opening, inclusive.
    roster = proof.successor_roster
    if (
        roster.study != new.study
        or roster.owner_id != new.owner_id
        or roster.trial_id != proof.plan.trial_id
        or roster.approval != new.approval
        or roster.samples[0] != successor.sample
        or roster.samples[0] == roster.samples[1]
        or not roster.samples[1].int
        or roster.review != R2_LIMIT
        or roster.deadline != new.deadline
        or roster.stopped != successor.withdrawn
        or not roster.opens <= successor.opened < roster.deadline
        or roster.deadline - roster.opens > timedelta(hours=3)
    ):
        raise ValueError("Different fourth successor roster.")
    identities = {old.owner_id, old.study, old.ticket, new.study, new.ticket}
    preview_pins = {
        pin.old_seal,
        pin.seal,
        pin.history_pin,
        pin.projection_pin,
        pin.ledger_pin,
        pin.decision,
    }
    if (
        pin.singleton != 1
        or pin.owner_id != old.owner_id
        or pin.ledger_pin != old.ledger_pin
        or pin.old_seal != old.seal
        or pin.decision != origin.decision
        or pin.release != new.release
        or not panel.withdrawn <= pin.born <= proof.successor_roster.opens
        or not timedelta(0) < pin.cutoff - pin.born <= timedelta(hours=3)
        or not pin.study.int
        or not pin.ticket.int
        or pin.study == pin.ticket
        or pin.study in identities
        or pin.ticket in identities
        or old.approval == new.approval
        or len({old.seal, new.seal, pin.seal}) != 3
        or len({old.history_pin, new.history_pin, pin.history_pin}) != 3
        or len({old.projection_pin, new.projection_pin, pin.projection_pin}) != 3
        or len(preview_pins) != 6
    ):
        raise ValueError("Different fourth successor preview.")


def verify_lineage(
    history: tuple[Panel, ...], anchors: tuple[Anchor | FourthEvidence, ...]
) -> Exclusion:
    """Verify the historical prefix in order, without reconstructing R4 seals."""
    if (
        type(history) is not tuple
        or type(anchors) is not tuple
        or len(history) != 9
        or len(anchors) != 9
    ):
        raise ValueError("Incomplete preview lineage.")
    if any(isinstance(a, FourthEvidence) and n != 4 for n, a in enumerate(anchors, 3)):
        raise ValueError("Misplaced fourth evidence.")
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
        require_utc(panel.opened)
        require_utc(panel.withdrawn)
        if (
            panel.singleton != n
            or panel.owner != origin.owner
            or panel.old_study != origin.old_study
            or panel.old_task != origin.old_task
            or panel.ledger_pin != origin.ledger_pin
            or panel.opened > panel.withdrawn
            or (previous is not None and previous.withdrawn > panel.opened)
        ):
            raise ValueError("Foreign or unordered preview plan.")
        if isinstance(proof, FourthEvidence):
            fourth = FourthEvidence.model_validate(proof)
            successor = Panel.model_validate(history[2])
            require_utc(successor.opened)
            _check_fourth_plan(panel, fourth, origin)
            _check_fourth_markers(fourth)
            _check_fourth_activity(fourth)
            _check_fourth_preview(panel, fourth, origin, successor)
            tip = None
        else:
            anchor = Anchor.model_validate(proof)
            require_utc(anchor.withdrawn)
            for name in _Plan.model_fields:
                if getattr(panel, name) != getattr(anchor, name):
                    raise ValueError("Foreign or unordered preview plan.")
            tip = anchor.tip
        if previous is not None and n in (4, 7):
            expected = previous.decision
            if n == 7:
                value = (
                    f"gml-panel-unstarted-v1:{panel.seal}:{panel.binding}:{expected}"
                )
                expected = sha256(value.encode("ascii")).hexdigest()
            if panel.decision != expected:
                raise ValueError("Changed unstarted plan link.")
        _check_panel(panel, tip)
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
