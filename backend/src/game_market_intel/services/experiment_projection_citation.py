"""Rebind checked, unsigned evidence without replaying a physical acquisition.

Only the reviewed digest set can be cited. The two windows have disjoint
budgets and clocks. A reference needs its own committed decision before the
application can resolve a single byte of the three historical projections.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    LOOKUP,
    ROOT,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        LookupRetry,
        ProjectionCitation,
        Registration,
    )
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Ticket,
    )
    from game_market_intel.research_reports.quality_pair.experiment_sources import Trace

    from .experiment_native_capacity import SealedSources
    from .experiment_steps import Document


def comparison_history(
    retry: LookupRetry, retained: SealedSources | None, prior: frozenset[UUID]
) -> frozenset[UUID]:
    """Remove only the already charged physical comparison permits for this check."""
    paid = retry.comparison
    if (
        paid is None
        or not set(paid.permits) <= prior
        or digest(sorted(map(str, prior))) != retry.history
        or (retry.dispatch_retry is None) != (retained is None)
    ):
        raise PermissionError("Unverified prior comparison contacts.")
    previous = prior.difference(paid.permits)
    if retained is not None:
        report = retained.report
        receipts = report.trace.receipts
        keys = {r.permit for r in receipts}
        if (
            report.inherited is None
            or report.inherited.key != paid.receipt
            or tuple(r.permit for r in report.inherited.receipts) != paid.permits
            or report.receipt != report.trace.key
            or len(keys) != 4
            or not keys <= previous - retry.identities
            or any(not r.confirmed or not r.received for r in receipts)
        ):
            raise PermissionError("Wrong prior review receipts.")
        previous = previous.difference(keys)
    if digest(sorted(map(str, previous))) != paid.history:
        raise PermissionError("Different pre-comparison permit ledger.")
    return previous


def original(
    packet: Registration,
    ticket: Ticket,
    trace: Trace,
    prior: frozenset[UUID],
    *,
    retained: SealedSources | None = None,
) -> ProjectionCitation:
    """Validate the original eight permits as historical obligations only."""
    link = packet.continuation
    retry = link.lookup_retry if link else None
    old = retry.observer if retry else None
    item = packet.citation
    rows = trace.receipts
    path = contacts(ROOT + LOOKUP)
    permits = {r.permit for r in rows}
    paid = packet.comparison
    if paid and retry is not None:
        prior = comparison_history(retry, retained, prior)
    elif retained is not None:
        raise PermissionError("Unexpected retained comparison.")
    if (
        old is None
        or retry is None
        or item is None
        or ticket.lane != 2
        or ticket.ticket in retry.identities
        or ticket.binding == item.prior
        or not item.checked < packet.order.opens <= ticket.opens < item.until
        or item.until != packet.order.closes
        or trace.key != item.receipt
        or trace.owner != packet.order.owner
        or trace.study == packet.order.rules.study
        or trace.approval == packet.order.approval
        or trace.sample != old.sample
        or len(prior) != 22
        or digest(sorted(map(str, prior))) != (paid.history if paid else retry.history)
        or retry.permit not in prior - permits
        or not permits < prior
        or digest(sorted(map(str, prior - permits))) != old.history
        or tuple(r.call for r in rows) != path
        or any(not r.confirmed or not r.received for r in rows)
        or item.checked - rows[0].issued
        >= timedelta(seconds=packet.acquisition_seconds)
        or item.proof != old.proposal
        or item.proof
        != digest(
            [
                "native-root-mark-v1",
                str(old.ticket),
                item.prior,
                item.scope,
                item.receipt,
            ]
        )
    ):
        raise PermissionError("Mismatched historical collection or prior ledger.")
    trace.compare(
        path,
        expected=item.receipt,
        bindings=tuple(r.scope for r in rows),
        seen=set(prior - permits),
        start=rows[0].issued,
        end=item.cutoff,
    )
    return item


def documents(
    packet: Registration, rows: tuple[tuple[int, bytes], ...]
) -> tuple[Document, ...]:
    """Only for the read following the new reference checkpoint."""
    from .experiment_steps import Document

    link = packet.continuation
    retry = link.lookup_retry if link else None
    old = retry.observer if retry else None
    item = packet.citation
    if (
        item is None
        or old is None
        or tuple(i for i, _ in rows) != (ROOT[0], ROOT[1], LOOKUP[0])
    ):
        raise PermissionError("Missing historical projection.")
    result = []
    for (slot, raw), checksum in zip(rows, item.checksums, strict=True):
        if (
            type(raw) is not bytes
            or not 0 < len(raw) <= 4194304
            or sha256(raw).hexdigest() != checksum
        ):
            raise PermissionError("Wrong retained document digest.")
        try:
            doc = Document.model_validate_json(raw)
        except ValueError:
            raise PermissionError("Invalid retained document.") from None
        require_utc(doc.captured)
        if (
            doc.pack() != raw
            or doc.ticket != old.ticket
            or doc.sample != old.sample
            or doc.slot != slot
            or doc.prior != item.prior
            or doc.captured > item.cutoff
        ):
            raise PermissionError("Wrong predecessor projection.")
        result.append(doc)
    if result[-1].captured != item.cutoff:
        raise PermissionError("Different price cutoff.")
    return tuple(result)


def require_group(doc: Document, trace: Trace, at: datetime) -> None:
    from .experiment_steps import subset

    group = subset(trace, doc.slot)
    if not group.receipts or doc.captured > at:
        raise PermissionError("Missing reference group.")
    group.compare(
        tuple(r.call for r in group.receipts),
        expected=doc.receipts,
        bindings=(doc.binding,) * len(group.receipts),
        seen=set(),
        start=trace.receipts[0].issued,
        end=doc.captured,
    )
