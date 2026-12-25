"""Read completed Steam and price projections on their active study lease.

The original acquisition interval is checked at its immutable checkpoint.
Current authority and expiry are checked separately. A read failure never
enters the acquisition code path. Reassembly still requires independent
subject, selection, rights and strategy verification.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_comparison_prefix import (
    PaidComparison,
    restore,
)
from game_market_intel.services.experiment_projection_citation import (
    documents as cited_documents,
)
from game_market_intel.services.experiment_projection_citation import require_group
from game_market_intel.services.experiment_steps import Document, verify_at
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.sources.itad_projection import ItadSnapshot

if TYPE_CHECKING:
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Registration,
    )
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Entry,
        Journal,
        Ticket,
    )
    from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
    from game_market_intel.services.experiment_bridge import Worker
    from game_market_intel.services.experiment_reference_gate import Evidence


def _pages(
    reg: Registration,
    evidence: Evidence,
    ticket: Ticket,
    row: tuple[int, bytes],
) -> Document:
    """Reconcile the original signed page group before exposing it to replay."""
    retained = evidence.sources.order.lanes[ticket.lane - 1].retained
    slot, raw = row
    if (
        ticket.lane != 2
        or retained is None
        or reg.dispatch_retry is None
        or type(slot) is not int
        or slot != HISTORY + 2
        or type(raw) is not bytes
        or not 0 < len(raw) <= 4194304
    ):
        raise PermissionError("Missing the closed comparison.")
    prior = retained.plan
    report = retained.report
    trace = report.trace
    try:
        doc = Document.model_validate_json(raw)
    except ValueError:
        raise PermissionError("Invalid retained review projection.") from None
    data = doc.data
    require_utc(doc.captured)
    if (
        doc.pack() != raw
        or doc.slot != slot
        or doc.ticket == ticket.ticket
        or doc.sample != trace.sample
        or doc.sample != prior.target.sample
        or report.receipt != trace.key
        or (trace.owner, trace.study, trace.approval)
        != (prior.owner, prior.study, prior.approval)
        or trace.owner != reg.order.owner
        or doc.context
        != digest(
            [
                reg.dispatch_retry,
                prior.target.key,
                doc.model_dump(mode="json", exclude={"context"}, warnings="error"),
            ]
        )
        or not prior.opens <= doc.captured <= report.checked <= retained.sealed
        or retained.sealed >= min(ticket.opens, prior.closes)
        or tuple(r.call for r in trace.receipts) != contacts((54, 55, 56, 57))
        or not isinstance(data, Projected)
        or data.igdb is not None
        or data.steam is not None
        or data.row.source.stream != "steam_reviews"
        or data.row.official_site_record is not None
        or not data.row.has_substantive_evidence
    ):
        raise PermissionError("Different or incomplete comparison.")
    require_group(doc, trace, report.checked)
    return doc


def unpack(
    worker: Worker,
    entry: Entry,
    trace: Trace,
    rows: tuple[tuple[int, bytes], ...],
) -> tuple[Document, ...]:
    """Verify canonical projections against the actual grouped receipts."""
    if worker.ticket.stopped is not None:
        raise PermissionError("No active worker ticket.")
    return documents(worker.bridge.registration, worker.ticket, entry, trace, rows)


def documents(
    reg: Registration,
    ticket: Ticket,
    entry: Entry,
    trace: Trace,
    rows: tuple[tuple[int, bytes], ...],
) -> tuple[Document, ...]:
    """Use the actual original ticket. No worker claim, clock reset or dispatch."""
    entry.check()
    link = reg.continuation
    root = entry.kind == "collection"
    if (
        link is None
        or ticket.lane < 1
        or entry.ticket != ticket.ticket
        or entry.kind not in ("collection", "strategy")
        or entry.position != (0 if root else 2)
        or root
        and (ticket.lane == 1 or entry.prior != ticket.binding)
        or entry.content != entry.evidence.encode("ascii")
    ):
        raise PermissionError("Not the selected source checkpoint.")
    if root and reg.citation is not None:
        if (
            ticket.lane != 2
            or entry.evidence != reg.citation.proof
            or trace.receipts
            or not ticket.opens <= entry.recorded < reg.citation.until
        ):
            raise PermissionError("No matching new-use checkpoint.")
        return cited_documents(reg, rows)
    path = tuple(k for k in reg.effective_path(ticket.lane) if (k < HISTORY) == root)
    starts = tuple(k for k, _, _ in TURNS if k in path)
    if (
        not starts
        or tuple(k for k, _ in rows) != starts
        or tuple(x.call for x in trace.receipts) != contacts(path)
        or len({x.permit for x in trace.receipts}) != len(path)
    ):
        raise PermissionError("Missing, duplicate or unrelated source group.")
    docs = []
    prior = ticket.opens
    for first, raw in rows:
        if type(raw) is not bytes or not 0 < len(raw) <= 4194304:
            raise PermissionError("Unavailable source projection.")
        try:
            doc = Document.model_validate_json(raw)
        except ValueError:
            raise PermissionError("Invalid source projection.") from None
        verify_at(reg, ticket, doc, trace, entry.recorded, entry.prior)
        value = doc.data
        call = trace.receipts[path.index(first)]
        if (
            type(first) is not int
            or doc.slot != first
            or doc.pack() != raw
            or not prior <= call.issued <= doc.captured
            or call.scope != doc.binding
        ):
            raise PermissionError("Changed source projection.")
        if call.call.provider == "steam":
            stream = "steam_store" if call.call.stage == "store" else "steam_reviews"
            if (
                not isinstance(value, Projected)
                or value.igdb is not None
                or value.steam is not None
                or value.row.source.stream != stream
                or value.row.official_site_record is not None
                or not value.row.has_substantive_evidence
            ):
                raise PermissionError("Wrong or empty Steam material.")
        elif not isinstance(
            value, HistorySnapshot if first == HISTORY else ItadSnapshot
        ):
            raise PermissionError("Unexpected pricing projection.")
        docs.append(doc)
        prior = doc.captured
    return tuple(docs)


def _controls(reg: Registration, row: tuple[int, bytes]) -> Inputs:
    """Decode only the authorized prior input, never a candidate result."""
    pin = reg.frozen
    slot, raw = row
    if (
        pin is None
        or type(slot) is not int
        or slot != 7
        or type(raw) is not bytes
        or not 0 < len(raw) <= 4194304
        or sha256(raw).hexdigest() != pin.checksum
    ):
        raise PermissionError("Missing frozen comparison material.")
    try:
        value = Inputs.model_validate_json(raw)
        if (
            value.spec.study != pin.study
            or value.spec.sample != pin.sample
            or value.model_dump_json().encode() != raw
        ):
            raise PermissionError("Different frozen comparison material.")
    except ValueError:
        raise PermissionError("Invalid frozen comparison material.") from None
    return value


def read(
    worker: Worker,
    journal: Journal,
    evidence: Evidence,
    *,
    strategy: bool,
    until: datetime,
    comparison_trace: Trace | None = None,
    paid: list[PaidComparison] | None = None,
    frozen_inputs: list[Inputs] | None = None,
) -> tuple[Document, ...]:
    """One independent transaction for the groups in a completed phase."""
    require_utc(until)
    b = worker.bridge
    gate = b.reference_gate
    current = evidence.current
    prior = current.prior
    pin = evidence.observed
    ticket = worker.ticket
    index = int(strategy)
    if (
        type(strategy) is not bool
        or gate is None
        or b.permit is None
        or pin != gate.expected
        or pin.key != gate.approval
        or ticket != journal.ticket
        or ticket.stopped is not None
        or not ticket.lane
        or journal.head != worker.lease.head
        or b.registration != current.suffix.target
        or pin.seal != b.registration.seal
        or current.sample != b.registration.targets[ticket.lane - 1].sample
        or len(journal.checkpoints) <= index
        or until > min(prior.until, pin.expires, ticket.deadline, worker.lease.until)
    ):
        raise PermissionError("No current source authority.")
    if ticket.lane == 2 and b.registration.third is not None:
        # Generation one only binds the two citations. The dedicated review
        # and all later reads require a different worker on a successor lease.
        if (
            strategy
            or worker.lease.fence < 2
            or len(journal.checkpoints) < 2
            or journal.checkpoints[1].generation != 1
            or journal.checkpoints[1].worker == worker.agent
        ):
            raise PermissionError("No dedicated comparison read lease.")
        journal.draft_completion(b.registration)
    needs_controls = (
        ticket.lane == 2
        and b.registration.frozen is not None
        and len(journal.checkpoints) == 3
    )
    if needs_controls != (frozen_inputs is not None):
        raise PermissionError("Different frozen comparison read stage.")
    if needs_controls:
        inventory = journal.checkpoints[2]
        inventory.check()
        if (
            strategy
            or comparison_trace is None
            or paid != []
            or frozen_inputs != []
            or journal.position != 3
            or journal.steps
            or inventory.kind != "inventory"
            or inventory.position != 3
            or inventory.ticket != ticket.ticket
            or inventory.prior != journal.checkpoints[1].head
            or inventory.head != journal.head
            or not ticket.opens <= inventory.recorded <= b.clock() < until
        ):
            raise PermissionError("No current frozen comparison inventory.")
    mark = journal.checkpoints[index]
    if mark.kind != ("strategy" if strategy else "collection"):
        raise PermissionError("Wrong source checkpoint.")

    def check() -> None:
        b.current()
        if not mark.recorded <= prior.now <= b.clock() < until:
            raise PermissionError("Expired source authority.")

    check()
    trace = worker.trace(strategy=strategy)
    check()
    args = (*worker.args(journal.head), mark.head, mark.evidence, pin.rights, until)
    scope = b.approval.scope
    with b.factory(scope.owner) as tx:
        check()
        rows = tx.evaluation.sealed_sources(scope, args)
    check()
    if b.registration.comparison is not None and ticket.lane == 2 and not strategy:
        inherited = b.registration.dispatch_retry is not None
        settled = b.registration.third is not None
        if (
            comparison_trace is None
            or paid != []
            or len(rows) != 7 + int(inherited) + int(settled) + int(needs_controls)
            or (settled and not inherited)
            or (needs_controls and not settled)
        ):
            raise PermissionError("Missing comparison inheritance or duplicate read.")
        result = unpack(worker, mark, trace, rows[:3])
        prefix = restore(
            b.registration,
            comparison_trace,
            rows[3:7],
            third=rows[8] if settled else None,
        )
        if inherited:
            pages = _pages(b.registration, evidence, ticket, rows[7])
            check()
            prefix = replace(prefix, reviews=pages)
        if frozen_inputs is not None:
            controls = _controls(b.registration, rows[-1])
            check()
            frozen_inputs.append(controls)
        else:
            check()
        paid.append(prefix)
    else:
        if comparison_trace is not None or frozen_inputs is not None:
            raise PermissionError("Unexpected comparison authority.")
        result = unpack(worker, mark, trace, rows)
        check()
    return result
