"""Narrow execution-version association for a reviewed, already reserved draft.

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
        checks = {
            self.authorization,
            self.security,
            self.compatibility,
            self.readback,
        }
        link = registration.continuation
        if (
            release != self.execution
            or self.execution == self.issuer
            or self.issuer != registration.deployment
            or registration.seal != self.seal
            or link is None
            or link.draft is None
            or len(registration.targets) != 2
            or len(checks) != 4
            or "0" * 64 in checks
        ):
            raise PermissionError("Unrelated execution repair.")
        return self.issuer

    def current(self, registration: Registration, release: str, now: datetime) -> str:
        for stamp in (self.observed, self.until, now):
            require_utc(stamp)
        order = registration.order
        if not order.opens <= self.observed <= now < self.until == order.closes:
            raise PermissionError("Inactive execution repair.")
        return self.match(registration, release)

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
