"""SC153. Verify separately approved uses before the second-lane sign-off.

No query, grant, transport, or original-material reader. The independent
controller supplies its own inspection digest, current rights and restricted
ledger metadata. Inspection and use checks require no historical body.
Only callers with separate in-memory custody may verify a full prefix.
A check neither signs an old proposal nor resets a dispatch clock.
"""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Reply,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    control_answer,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services.experiment_comparison_prefix import PaidComparison
from game_market_intel.services.experiment_continuation import Use
from tools.experiment_comparison_answers import Paid
from tools.experiment_comparison_transfer import verify_book
from tools.experiment_reference_operator import Evidence
from tools.experiment_source_timing import check_pin


def comparison_authority(
    *,
    prior_seal: str,
    head: str,
    inspection: str,
    opens: datetime,
    until: datetime,
    uses: tuple[Use, ...],
) -> str:
    """Commit to four current use decisions on their own retention clocks."""
    for pin in (prior_seal, head, inspection):
        if type(pin) is not str:
            raise PermissionError("Invalid comparison commitment.")
        check_pin(pin)
    require_utc(opens)
    require_utc(until)
    layout = (
        ("settled", 1),
        ("settled", 2),
        ("strategy", HISTORY),
        ("strategy", HISTORY + 1),
    )
    if (
        opens >= until
        or type(uses) is not tuple
        or any(
            type(u) is not Use
            or type(u.position) is not int
            or type(u.permission) is not str
            or type(u.original) is not str
            for u in uses
        )
        or tuple((u.kind, u.position) for u in uses) != layout
        or len({u.permission for u in uses}) != len(layout)
        or len({u.original for u in uses}) != len(layout)
    ):
        raise PermissionError("Missing or repeated comparison permission.")
    for item in uses:
        check_pin(item.original)
        check_pin(item.permission)
        for stamp in (item.valid_from, item.right_end, item.retention_end):
            require_utc(stamp)
        try:
            validated = Use.model_validate(item.model_dump(warnings="error"))
        except (TypeError, ValueError):
            raise PermissionError("Invalid comparison purpose or grant.") from None
        if (
            validated != item
            or item.withdrawn
            or item.valid_from > opens
            or min(item.right_end, item.retention_end) < until
        ):
            raise PermissionError("Comparison permission unavailable.")
    return digest(
        [
            "comparison-use-v1",
            prior_seal,
            head,
            inspection,
            opens.isoformat(),
            until.isoformat(),
            [u.model_dump(mode="json") for u in uses],
        ]
    )


def _inspected_pair(
    packet: Registration, trace: Trace, inspection: str
) -> ComparisonPrefix:
    """The two historical calls must precede the new use and match in order."""
    if type(packet) is not Registration or type(trace) is not Trace:
        raise PermissionError("Missing comparison metadata.")
    pin = packet.comparison
    if pin is None or type(inspection) is not str or inspection != pin.check:
        raise PermissionError("Unconfirmed comparison inspection.")
    calls = contacts((HISTORY, HISTORY + 1))
    try:
        packet.pack()
        if Trace.model_validate(trace.model_dump(warnings="error")) != trace:
            raise PermissionError("Changed comparison receipt.")
        trace.compare(
            calls,
            expected=pin.receipt,
            bindings=tuple(r.scope for r in trace.receipts),
            seen=set(),
            start=pin.completed,
            end=packet.order.opens,
        )
    except (TypeError, ValueError):
        raise PermissionError("Invalid comparison metadata.") from None
    first, second = trace.receipts
    if (
        trace.owner != packet.order.owner
        or not trace.study.int
        or trace.study == packet.order.rules.study
        or trace.sample != pin.sample
        or (first.call, second.call) != calls
        or (first.permit, second.permit) != pin.permits
        or first.observed is None
        or first.observed > second.issued
        or second.observed is None
        or second.observed >= packet.order.opens
        or not first.received
        or not second.received
    ):
        raise PermissionError("Different paid or retained comparison inventory.")
    return pin


def verify_uses(
    packet: Registration,
    trace: Trace,
    *,
    checked: datetime,
    inspection: str,
    uses: tuple[Use, ...],
    records: tuple[Record, ...],
) -> None:
    """Independently recheck the four use decisions without reading bodies."""
    require_utc(checked)
    pin = _inspected_pair(packet, trace, inspection)
    if not packet.order.opens <= checked < min(pin.until, packet.order.closes):
        raise PermissionError("Unconfirmed comparison inspection.")
    if (
        comparison_authority(
            prior_seal=pin.prior_seal,
            head=pin.head,
            inspection=inspection,
            opens=packet.order.opens,
            until=packet.order.closes,
            uses=uses,
        )
        != pin.authority
    ):
        raise PermissionError("Changed comparison use decision.")
    if type(records) is not tuple or len(records) != 2:
        raise PermissionError("Missing comparison ledger metadata.")
    try:
        # A detached copy may have skipped validation. Verify the typed postings
        # too, since the original per-record digest excludes posting balances.
        for row in records:
            if (
                type(row) is not Record
                or Record.model_validate(row.model_dump(warnings="error")) != row
                or row.dispatched is None
                or row.dispatched > pin.completed
            ):
                raise PermissionError("Invalid comparison ledger metadata.")
        verify_book(packet.order.owner, trace.study, trace.approval, pin, records)
    except (TypeError, ValueError):
        raise PermissionError("Invalid comparison ledger metadata.") from None
    if tuple(u.original for u in uses) != (
        *(r.binding() for r in records),
        *pin.checksums,
    ):
        raise PermissionError("Different paid or retained comparison inventory.")


def verify_inspection(
    packet: Registration,
    trace: Trace,
    *,
    paid: Paid,
    inspection: str,
    operations: str,
    receipt: str,
    groups: tuple[tuple[int, str], ...],
) -> None:
    """Bind a separately verified, unsigned inspection to this registration.

    The caller verifies custody and the pinned original receipt before decoding.
    No authority to load the inspected content is needed or implied.
    """
    pin = _inspected_pair(packet, trace, inspection)
    if type(paid) is not Paid:
        raise PermissionError("Missing retained comparison result.")
    require_utc(paid.completed)
    if (
        type(operations) is not str
        or operations != digest([str(o) for o in pin.operations])
        or type(receipt) is not str
        or receipt != pin.receipt
        or type(groups) is not tuple
        or len(groups) != 2
        or any(
            type(item) is not tuple
            or len(item) != 2
            or type(item[0]) is not int
            or type(item[1]) is not str
            for item in groups
        )
        or groups != ((HISTORY, pin.checksums[0]), (HISTORY + 1, pin.checksums[1]))
        or type(paid.consumed) is not int
        or paid
        != Paid(
            pin.head,
            pin.ledger,
            pin.collection,
            pin.inputs,
            pin.outputs,
            pin.completed,
            pin.consumed,
        )
    ):
        raise PermissionError("Different retained comparison inspection.")


def third_authority(
    *,
    prior_seal: str,
    head: str,
    ledger: str,
    opens: datetime,
    until: datetime,
    use: Use,
) -> str:
    """Bind the new use of position three to its own ledger, including postings."""
    if type(use) is not Use:
        raise PermissionError("Missing third answer permission.")
    for value in (prior_seal, head, ledger, use.permission):
        if type(value) is not str:
            raise PermissionError("Invalid third answer commitment.")
        check_pin(value)
    for stamp in (opens, until, use.valid_from, use.right_end, use.retention_end):
        require_utc(stamp)
    if (
        Use.model_validate(use.model_dump(warnings="error")) != use
        or (use.kind, use.position, use.original) != ("settled", 3, ledger)
        or use.withdrawn
        or not use.valid_from <= opens < until <= min(use.right_end, use.retention_end)
    ):
        raise PermissionError("Third answer permission unavailable.")
    return digest(
        [
            "comparison-third-use-v1",
            prior_seal,
            head,
            ledger,
            opens.isoformat(),
            until.isoformat(),
            use.model_dump(mode="json"),
        ]
    )


@dataclass(frozen=True, repr=False)
class VerifiedComparison:
    """In-memory replay inputs only. No attestation or right to dispatch."""

    seal: str
    ticket: Ticket
    head: str
    checked: datetime
    answers: tuple[Answer, Answer]
    third: Reply
    policy: ResearchCostPolicy


@dataclass(frozen=True, repr=False)
class ThirdInspection:
    """The original stopped second ticket and a separate grant for this use."""

    registration: Registration
    ticket: Ticket
    entries: tuple[Entry, ...]
    record: Record
    use: Use
    policy: ResearchCostPolicy

    def replay(self, packet: Registration) -> Reply:
        saved, pair = packet.third, packet.comparison
        original, t = self.registration, self.ticket
        paid, citation = original.comparison, original.citation
        if (
            saved is None
            or pair is None
            or paid is None
            or citation is None
            or packet.citation is None
            or original.third is not None
            or original.seal != saved.prior_seal
            or original.trial != packet.trial
            or original.order.owner != packet.order.owner
            or original.order.rules.study == packet.order.rules.study
            or original.order.approval == packet.order.approval
            or original.seal_retry != packet.seal_retry
            or original.dispatch_retry != packet.dispatch_retry
            or paid.model_dump(exclude={"authority", "until"})
            != pair.model_dump(exclude={"authority", "until"})
            or citation.model_dump(exclude={"check", "until"})
            != packet.citation.model_dump(exclude={"check", "until"})
            or t.lane != 2
            or t.ticket != saved.ticket
            or t.stopped is None
            or not t.opens <= saved.checked < saved.completed < t.deadline
            or not saved.completed <= t.stopped <= packet.order.opens
            or self.record.sample != saved.sample
            or self.record.operation != saved.operation
            or self.record.response != saved.response_hash
            or self.record.request != saved.request
            or self.record.evidence != saved.response
            or self.record.consumed != saved.consumed
            or self.record.state != "answered"
            or digest(self.record.model_dump(mode="json")) != saved.ledger
            or third_authority(
                prior_seal=saved.prior_seal,
                head=saved.head,
                ledger=saved.ledger,
                opens=packet.order.opens,
                until=packet.order.closes,
                use=self.use,
            )
            != saved.authority
        ):
            raise PermissionError("Different third answer, rights or settlement.")
        previous = Journal.read(
            original.order,
            t,
            self.entries,
            (self.record,),
            expected=original.scope,
            head=saved.head,
            policy=self.policy,
            registration=original,
        )
        root, strategy = previous.checkpoints
        (step,) = previous.steps
        if (
            previous.references != pair.operations
            or root.head != saved.root_head
            or root.evidence != saved.root
            or root.content != saved.root.encode("ascii")
            or strategy.evidence != saved.strategy_proof
            or strategy.content != saved.strategy_proof.encode("ascii")
            or not root.recorded <= saved.checked <= saved.approved <= strategy.recorded
            or previous.draft_completion(original) != saved.completed
            or step.reply is None
        ):
            raise PermissionError("Unverified third answer chronology.")
        control_answer(step)
        return step.reply


def verify_prefix(
    *,
    packet: Registration,
    authority: Evidence,
    ticket: Ticket,
    journal: Journal,
    prefix: PaidComparison,
    checked: datetime,
    inspection: str,
    uses: tuple[Use, ...],
    records: tuple[Record, ...],
    third: ThirdInspection | None = None,
) -> VerifiedComparison | None:
    """Check the cited root and each physical ledger on its own original ticket."""
    require_utc(checked)
    authority.check(packet)
    authority.fields()
    ticket.schedule(packet.order)
    pin, citation = packet.comparison, packet.citation
    if (
        pin is None
        or citation is None
        or prefix.pin != pin
        or pin.check != inspection
        or ticket.lane != 2
        or ticket.stopped is not None
        or ticket != journal.ticket
        or not ticket.opens <= checked < min(ticket.deadline, pin.until)
        or journal.references != ticket.references(packet)
        or journal.references != packet.second_prefix
        or (third is not None) != (packet.third is not None)
        or journal.carried
        or (len(journal.checkpoints), journal.position) not in ((1, 2), (2, 3))
    ):
        raise PermissionError("Not an approved comparison or draft review.")
    root = journal.checkpoints[0]
    root.check()
    if (
        root.ticket != ticket.ticket
        or (root.kind, root.position, root.seq) != ("collection", 0, 1)
        or root.prior != ticket.binding
        or root.evidence != citation.proof
        or root.content != citation.proof.encode("ascii")
        or not ticket.opens <= root.recorded <= checked
        or (journal.position == 2 and root.head != journal.head)
        or (journal.position == 3 and journal.inventory_start(packet) > checked)
    ):
        raise PermissionError("Unconfirmed collection reference.")
    verify_uses(
        packet,
        prefix.trace,
        checked=checked,
        inspection=inspection,
        uses=uses,
        records=records,
    )
    documents = (prefix.history, prefix.store)
    for i, (row, reply, answer, document) in enumerate(
        zip(records, prefix.replies, prefix.answers, documents, strict=True)
    ):
        remote = reply.remote
        reply.check(row, remote.binding)
        if (
            remote.binding.operation_id != row.operation
            or remote.binding.request_sha256 != answer.request_hash
            or remote.response_id != answer.response_id
            or sha256(reply.model_dump_json().encode()).hexdigest() != row.evidence
            or digest(reply.value) != pin.outputs[i]
            or digest(answer.value) != pin.outputs[i]
            or document.slot != HISTORY + i
            or document.ticket != pin.ticket
            or document.sample != pin.sample
            or document.prior != pin.head
            or sha256(document.pack()).hexdigest() != pin.checksums[i]
        ):
            raise PermissionError("Changed paid answer or comparison projection.")
    saved = packet.third
    if saved is None:
        if prefix.third is not None:
            raise PermissionError("Unexpected third response.")
        return None
    if (
        type(third) is not ThirdInspection
        or third.use.permission in {u.permission for u in uses}
        or journal.steps
        or journal.head != journal.checkpoints[1].head
        or saved.response_hash in {r.response for r in records}
        or saved.ticket == pin.ticket
        or saved.checked <= pin.completed
        or saved.completed >= ticket.opens
    ):
        raise PermissionError("Unconfirmed third response or duplicate control.")
    strategy = journal.checkpoints[1]
    strategy.check()
    if (
        strategy.ticket != ticket.ticket
        or (strategy.kind, strategy.position, strategy.seq) != ("strategy", 2, 2)
        or strategy.prior != root.head
        or strategy.evidence != saved.strategy_proof
        or strategy.content != saved.strategy_proof.encode("ascii")
        or not root.recorded <= strategy.recorded <= checked
        or root.generation != 1
        or strategy.generation != root.generation
        or strategy.worker != root.worker
    ):
        raise PermissionError("Different retained strategy checkpoint.")
    reply = third.replay(packet)
    if reply != prefix.third:
        raise PermissionError("Different paid third response.")
    return VerifiedComparison(
        packet.seal, ticket, journal.head, checked, prefix.answers, reply, third.policy
    )
