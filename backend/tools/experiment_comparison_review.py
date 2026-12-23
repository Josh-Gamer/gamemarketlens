"""SC153. Verify separately approved uses before the second-lane sign-off.

No query, grant, transport, or original-material reader. The independent
controller supplies its own inspection digest, current rights and restricted
ledger metadata. Inspection and use checks require no historical body.
Only callers with separate in-memory custody may verify a full prefix.
A check neither signs an old proposal nor resets a dispatch clock.
"""

from datetime import datetime
from hashlib import sha256

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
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
) -> None:
    """Check a freshly cited root, the original ledger and retained evidence."""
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
        or journal.references != pin.operations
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
            raise PermissionError("Changed original answer or comparison projection.")
