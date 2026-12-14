"""Read a reviewed source projection under a new, independent window.

Only the restricted host may provide readback, rights and linkage callbacks.
This is never a permit for a request or a substitute for a database receipt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.models import IdentityResolveData
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Closure,
    lineage,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Trace,
    group,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import ItadBinding, ItadSnapshot

from .experiment_collection import Projected
from .experiment_permissions import License, Terms
from .experiment_steps import Document, subset


class Link(Frozen):
    """Decision pin. The database is authoritative for original bytes and calls."""

    version: Literal["study-transfer-v1"]
    batch: Hash
    source: Hash
    closing: Hash
    ticket: UUID
    slot: int = Field(strict=True, ge=1, le=16)
    checksum: Hash
    proof: Hash
    trace: Hash
    protocol: Hash
    destination: Hash
    grant: Hash
    target: UUID
    expires: datetime

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Window:
    registration: Registration
    ticket: Ticket
    rights: License
    terms: Terms
    batch: Hash

    def require(self, at: datetime, *, closed: bool) -> None:
        reg, ticket, rights = self.registration, self.ticket, self.rights
        order = reg.order
        for stamp in (
            ticket.opens,
            ticket.deadline,
            rights.valid_from,
            rights.valid_until,
            at,
        ):
            require_utc(stamp)
        if not 1 <= ticket.lane <= len(reg.targets):
            raise PermissionError("Unrelated source lane.")
        subject = reg.targets[ticket.lane - 1]
        ticket.schedule(order)
        self.terms.bind(
            rights,
            subject,
            order,
            trial=reg.trial,
            expected_order=reg.scope,
            synthetic=rights.synthetic,
        )
        item = order.selections[ticket.lane - 1]
        lookup = Lookup(
            order=reg.scope,
            owner=order.owner,
            study=order.rules.study,
            target=item.target,
            approval=order.approval,
            unseen=item.unseen,
            evidence_rights=item.evidence_rights,
            opens=ticket.opens,
            closes=ticket.deadline,
        )
        lookup.check(subject, expected=ticket.binding, owner=order.owner, at=at)
        if (
            rights.unseen != item.unseen
            or (subject.sample, subject.key, subject.steam)
            != (item.sample, item.target, item.steam)
            or rights.key != item.evidence_rights
            or rights.target != subject.key
            or rights.owner != order.owner
            or rights.study != order.rules.study
            or rights.trial != reg.trial
            or rights.decision != order.approval
            or not rights.valid_from <= ticket.opens <= at < rights.valid_until
            or not order.opens <= ticket.opens < ticket.deadline <= order.closes
            or at >= ticket.deadline
            or closed != (ticket.stopped is not None)
        ):
            raise PermissionError("Unrelated, expired or withdrawn grant.")


@dataclass(frozen=True, repr=False)
class Archived:
    window: Window
    closure: Closure
    attempts: Trace
    raw: bytes


def extract(
    old: Archived,
    current: Window,
    link: Link,
    *,
    expected: Hash,
    protocol: Hash,
    now: datetime,
) -> Document:
    """Use original timestamps, bindings and permits. Never re-date an attempt."""
    source = old.window
    a, b = source.registration, current.registration
    epoch = old.closure
    lane = source.ticket.lane
    source.require(now, closed=True)
    current.require(now, closed=False)
    require_utc(link.expires)
    require_utc(epoch.stopped)
    if (
        type(link).model_validate_json(link.model_dump_json()) != link
        or expected != link.key
        or link.batch != current.batch
        or link.batch != source.batch
        or link.destination != b.seal
        or link.grant != current.rights.key
        or link.source != a.seal
        or link.source != epoch.seal
        or epoch.readback != link.closing
        or epoch.study != a.order.rules.study
        or epoch.lineage != lineage(a)
        or epoch.lineage != lineage(b)
        or not epoch.withdrawn
        or not epoch.reusable
        or epoch.opened != a.order.opens
        or epoch.unknown
        or epoch.dispatches
        or epoch.posted
        or epoch.assessed
        or epoch.reserved
        or epoch.completed_inputs
        or epoch.retained < 1
        or epoch.fault not in ("transient", "deterministic")
        or link.target != current.ticket.ticket
        or link.ticket != source.ticket.ticket
        or link.target == link.ticket
        or lane != current.ticket.lane
        or a.order.rules.study == b.order.rules.study
        or a.order.approval == b.order.approval
        or source.ticket.stopped is None
        or not source.ticket.stopped <= epoch.stopped <= b.order.opens
        or link.protocol != protocol
        or not now < link.expires
    ):
        raise PermissionError("Transfer outside independently approved scope.")
    for field in (
        "source_terms",
        "holder",
        "main_game",
        "purposes",
        "synthetic",
    ):
        if getattr(source.rights, field) != getattr(current.rights, field):
            raise PermissionError("Different source terms.")
    document = old.raw
    if (
        not 0 < len(document) <= 4194304
        or sha256(document).hexdigest() != link.checksum
    ):
        raise ValueError("Corrupt source material.")
    doc = Document.model_validate_json(document)
    trace = old.attempts
    first, last, _ = group(CALLS[link.slot - 1])
    prior = a.targets[lane - 1]
    evidence = subset(trace, first)
    require_utc(doc.captured)
    streams = {5: "igdb", 9: "steam_store", 10: "steam_reviews"}
    if (
        first != link.slot
        or doc.slot != first
        or (first == 1 and not isinstance(doc.data, IdentityResolveData))
        or (first == 1 and doc.binding != source.ticket.binding)
        or first == 14
        and (
            not isinstance(doc.data, ItadSnapshot)
            or not isinstance(doc.data.binding, ItadBinding)
            or doc.data.binding.steam_app_id != prior.steam
        )
        or first in streams
        and (
            not isinstance(doc.data, Projected)
            or doc.data.row.source.stream != streams[first]
        )
        or trace.key != link.trace
        or any(not r.confirmed for r in trace.receipts)
        or len({r.permit for r in trace.receipts}) != len(trace.receipts)
        or len({r.call for r in trace.receipts}) != len(trace.receipts)
        or any(r.call not in CALLS[:16] for r in trace.receipts)
        or len(trace.receipts) > epoch.usage.total - epoch.usage.verification
        or doc.pack() != document
        or doc.prior != source.ticket.binding
        or doc.ticket != source.ticket.ticket
        or doc.sample != prior.sample
        or doc.binding != link.proof
        or trace.sample != prior.sample
        or trace.owner != a.order.owner
        or trace.study != epoch.study
        or trace.approval != a.order.approval
        or not source.ticket.opens <= doc.captured <= source.ticket.stopped
        or doc.context
        != digest(
            [
                a.seal,
                prior.key,
                doc.model_dump(mode="json", exclude={"context"}, warnings="error"),
            ]
        )
    ):
        raise ValueError("Unbound source record.")
    evidence.compare(
        CALLS[first - 1 : last],
        expected=doc.receipts,
        bindings=(doc.binding,) * (last - first + 1),
        seen=set(),
        start=source.ticket.opens,
        end=doc.captured,
    )
    deadline = min(r.issued for r in trace.receipts) + timedelta(
        seconds=ACQUISITION_SECONDS
    )
    if now >= deadline or link.expires > min(
        deadline,
        source.ticket.deadline,
        source.rights.valid_until,
        current.ticket.deadline,
    ):
        raise PermissionError("Source freshness expired.")
    return doc
