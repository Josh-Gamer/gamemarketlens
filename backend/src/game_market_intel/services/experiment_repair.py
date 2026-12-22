"""Narrow execution-version association for two audited continuation points.

The existing manifest and database scope retain their issuing release. Only the
protected operator supplies the separately pinned association. Its digest covers
the original manifest, the live build, independent reviews and the exact journal
prefix. This is never a registration, new approval, or retry instruction.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from uuid import uuid5

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

if TYPE_CHECKING:
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Registration,
    )

    from .experiment_snapshot import Snapshot


class Repair(Frozen):
    version: Literal["retained-fourth-repair-v1"]
    schema_revision: Literal["r6rv0174"]
    manifest: Hash
    seal: Hash
    issuer: str = Field(pattern="^[0-9a-f]{40}$")
    execution: str = Field(pattern="^[0-9a-f]{40}$")
    inventory: Hash
    anchor: Hash
    request: Hash
    reserved: int = Field(strict=True, gt=0)
    authorization: Hash
    security: Hash
    compatibility: Hash
    readback: Hash
    observed: datetime
    until: datetime

    @property
    def key(self) -> Hash:
        return sha256(self.model_dump_json().encode()).hexdigest()

    def match(self, registration: Registration, release: str) -> str:
        """Validate the immutable pair, including when recording liabilities."""
        return _issuer(self, registration, release)

    def current(self, registration: Registration, release: str, now: datetime) -> str:
        return _current(self, registration, release, now)

    def verify(self, registration: Registration, snapshot: Snapshot) -> None:
        """Check a previously validated snapshot, including on later lanes."""
        link = registration.continuation
        if not snapshot.slices or link is None or link.draft is None:
            raise PermissionError("No signed predecessor.")
        first = snapshot.slices[0]
        if (
            first.ticket.lane != 1
            or first.ticket.ticket != link.ticket
            or not self.observed < first.ticket.deadline
            or len(first.entries) < 4
            or not first.records
        ):
            raise PermissionError("Missing repair position.")
        signed, held = first.entries[2:4]
        row = first.records[0]
        if (
            (signed.kind, signed.position, signed.head)
            != ("inventory", 3, self.inventory)
            or (held.kind, held.position, held.prior, held.head)
            != ("request", 4, signed.head, self.anchor)
            or held.recorded > self.observed
            or held.checksum != self.request
            or row.request != held.checksum
            or row.pin != held.evidence
            or row.slot != 4
            or row.sample != registration.targets[0].sample
            or row.operation != uuid5(link.ticket, "control-v1/4")
            or row.issued is None
            or row.issued > self.observed
            or not row.postings
            or row.postings[0].reason != "reserve"
            or row.postings[0].held_change != self.reserved
            or (row.dispatched is not None and row.dispatched <= self.observed)
        ):
            raise PermissionError("Different signed inventory or reservation.")


class InventoryRepair(Frozen):
    """A settled review is linked, with no new request at the observed head."""

    version: Literal["reviewed-inventory-repair-v1"]
    schema_revision: Literal["r6ko0177"]
    manifest: Hash
    seal: Hash
    issuer: str = Field(pattern="^[0-9a-f]{40}$")
    execution: str = Field(pattern="^[0-9a-f]{40}$")
    inventory: Hash
    checksum: Hash
    product: Hash
    authorization: Hash
    security: Hash
    compatibility: Hash
    readback: Hash
    observed: datetime
    until: datetime

    @property
    def key(self) -> Hash:
        return sha256(self.model_dump_json().encode()).hexdigest()

    def match(self, registration: Registration, release: str) -> str:
        link = registration.continuation
        if (
            link is None
            or link.review is None
            or link.recovery is None
            or link.recovery.product != self.product
        ):
            raise PermissionError("Unrelated review recovery.")
        return _issuer(self, registration, release)

    def current(self, registration: Registration, release: str, now: datetime) -> str:
        return _current(self, registration, release, now)

    def verify(self, registration: Registration, snapshot: Snapshot) -> None:
        """Bind the original head even after moving to the next sample or panel."""
        self.match(registration, self.execution)
        link = registration.continuation
        if not snapshot.slices or link is None:
            raise PermissionError("No inherited inventory.")
        first = snapshot.slices[0]
        ticket = first.ticket
        prefix = first.entries[:3]
        if (
            ticket.lane != 1
            or ticket.ticket != link.ticket
            or not ticket.opens <= self.observed < ticket.deadline
            or (ticket.stopped is not None and ticket.stopped <= self.observed)
            or [(e.kind, e.position) for e in prefix]
            != [("collection", 0), ("strategy", 2), ("inventory", 3)]
            or prefix[-1].head != self.inventory
            or prefix[-1].checksum != self.checksum
            or prefix[-1].recorded > self.observed
        ):
            raise PermissionError("Different signed inventory.")
        suffix = first.entries[3:]
        if suffix:
            inputs = suffix[0]
            if (inputs.kind, inputs.position, inputs.prior) != (
                "inputs",
                7,
                self.inventory,
            ) or inputs.recorded <= self.observed:
                raise PermissionError("Unrelated frozen inputs.")
        if first.records and (
            not suffix
            or first.records[0].slot != 13
            or first.records[0].sample != registration.targets[0].sample
            or first.records[0].issued is None
            or first.records[0].issued <= self.observed
        ):
            raise PermissionError("Unrelated first operation.")


type Association = Repair | InventoryRepair


def _issuer(patch: Association, registration: Registration, release: str) -> str:
    checks = {patch.authorization, patch.security, patch.compatibility, patch.readback}
    link = registration.continuation
    if (
        release != patch.execution
        or patch.execution == patch.issuer
        or patch.issuer != registration.deployment
        or registration.seal != patch.seal
        or link is None
        or link.draft is None
        or len(registration.targets) != 2
        or len(checks) != 4
        or "0" * 64 in checks
    ):
        raise PermissionError("Unrelated execution repair.")
    return patch.issuer


def _current(
    patch: Association, registration: Registration, release: str, now: datetime
) -> str:
    for stamp in (patch.observed, patch.until, now):
        require_utc(stamp)
    order = registration.order
    if not order.opens <= patch.observed <= now < patch.until == order.closes:
        raise PermissionError("Inactive execution repair.")
    return patch.match(registration, release)
