"""Advance an independently reviewed observation from the operator event loop.

This code never runs an HTTP request or provides its own witness. Existing
service workers draw from PostgreSQL. A single protected controller directory
spans restarts. An inconclusive write is reconciled, never repeated.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal
from uuid import UUID

from pydantic import Field, TypeAdapter
from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import (
    Entry,
    Interval,
    Unsettled,
)

from .bff_standing_audit import AuditReceipt, _pin
from .bff_standing_lanes import LANES
from .bff_standing_name import Observation
from .bff_standing_observer import Installation, Trigger, offer

if TYPE_CHECKING:
    from .bff_standing_monitor import Checked

type Transaction = Callable[[], AbstractContextManager[Connection]]
_CONTEXT = TypeAdapter(tuple[Installation, Trigger])


@dataclass(frozen=True, repr=False)
class Work:
    """Immutable handoff retained by the trusted scheduler, never the browser."""

    trigger: Trigger
    item: Observation
    parent: Annotated[UUID | None, Field(exclude_if=lambda v: v is None)] = None

    @property
    def observation(self) -> str:
        return sha256(self.item.model_dump_json(warnings="error").encode()).hexdigest()

    @staticmethod
    def slot(permission: str, ordinal: int, parent: UUID | None = None) -> str:
        if parent is None:
            return digest(["operator-offer-v1", permission, ordinal])
        if type(parent) is not UUID or not parent.int:
            raise Unsettled()
        return digest(["operator-offer-v2", permission, ordinal, str(parent)])

    @property
    def key(self) -> str:
        return self.slot(self.item.window.permission, self.item.ordinal, self.parent)

    def check_predecessor(self, prior: AuditReceipt | None) -> None:
        if prior is not None and (
            self.trigger.predecessor != prior.request
            or self.trigger.proof != prior.proof
            or self.trigger.previous_closed != prior.closed
            or self.item.previous != prior.request
            or self.item.result != prior.proof
        ):
            raise Unsettled()

    def proof(self, binding: Installation) -> str:
        context = _CONTEXT.dump_python(
            (binding, self.trigger), mode="json", warnings="error"
        )
        return digest(["operator-marker-v1", self.key, context, self.observation])


@dataclass(frozen=True)
class Progress:
    state: Literal["offered", "settling", "verify", "stopped"]
    observation: str
    ledger: str
    charged_http: int
    charged_bytes: int


@dataclass(frozen=True, slots=True, repr=False)
class PriorDelivery:
    """Local result of verifying the stopped cycle under its own sealed policy."""

    installation: Installation
    work: Work
    checked: Checked
    settled: str
    successor: Installation
    opening: str

    @property
    def receipt(self) -> AuditReceipt:
        return self.checked.receipt

    def check(self, current: Installation, view: Interval, last: Entry) -> AuditReceipt:
        old = self.installation
        old.check()
        if (
            self.successor != current
            or self.opening != view.commitment
            or current.cycle != 3
            or last.cycle != 2
            or old.cycle != last.cycle
            or last.lane not in ("identity", "prepared")
            or LANES[last.lane] not in old.window.uses
            or not old.client_delivery
            or last.delivered is not True
            or type(self.receipt) is not AuditReceipt
            or self.checked.marker != self.work.proof(old)
            or self.checked.seal != self.settled
            or self.work.observation != last.observation
            or old.requires_client(last.lane)
            != (self.receipt.client_receipt is not None)
        ):
            raise Unsettled()
        return self.receipt


@dataclass(frozen=True, repr=False)
class Watch:
    """Recheck on a trigger, a changed journal head or a worker restart.

    Supply independent operator transactions, current controls and clock.
    A verified predecessor includes the actual independent result audit,
    not just a closed stage. The write transaction commits on clean exit.
    """

    binding: Installation
    directory: Path
    reader: Transaction
    writer: Transaction
    current: Callable[[Trigger, Interval], bool]
    now: Callable[[], datetime]
    prior_audit: (
        Callable[[Installation, Interval], AuditReceipt | PriorDelivery] | None
    ) = None
    marker_room: Callable[[datetime], bool] | None = None

    def _check_prior_cycle(self, ordinal: int, view: Interval) -> AuditReceipt | None:
        """Check the last claimed draw before deployment reads and again at offer.

        The controller retrieves a verified audit from the previous scope's
        sealed records. Scope closure is required by enrolment. Decision
        withdrawal, in contrast, bars every scope. Never reissue an old job.
        """
        b = self.binding
        if b.cycle == 1 or ordinal != 1:
            return None
        last = next((row for row in reversed(view.history) if row.claimed), None)
        if last is None:
            # No standing draw in any earlier scope. The independent
            # pre-standing predecessor check in current still applies.
            return None
        if self.prior_audit is None or last.cycle >= b.cycle or not last.closed:
            raise Unsettled()
        result = self.prior_audit(b, view)
        if type(result) is PriorDelivery:
            receipt = result.check(b, view, last)
        elif type(result) is AuditReceipt:
            # A raw receipt cannot tell which companion policy the old scope used.
            if last.cycle > 1 and last.lane in ("identity", "prepared"):
                raise Unsettled()
            receipt = result
        else:
            raise Unsettled()
        if (
            receipt.withdrawn is not False
            or receipt.observation != last.observation
            or receipt.ordinal != last.ordinal
            or receipt.lane != last.lane
            or type(receipt.request) is not UUID
            or not receipt.request.int
            or receipt.request in (b.registration, b.trial, b.owner, b.origin)
            or not _pin(receipt.proof)
            or receipt.closed > last.expires
            or receipt.closed > b.window.starts
            or receipt.phases != 15
            or receipt.charged_http != last.http
            or receipt.charged_bytes != last.bytes
            or not receipt.bound_result
            or last.cycle > 1
            and last.lane in ("name", "profile")
            and b.requires_client(last.lane)
            and (last.delivered is not True or receipt.client_receipt is None)
            or receipt.calls < 4
            or (
                last.lane not in ("identity", "prepared")
                and receipt.calls != 4 + (last.wikidata_permits or 0)
            )
            or receipt.calls > last.http
            or not 0 < receipt.received <= receipt.reserved <= last.bytes
        ):
            raise Unsettled()
        require_utc(receipt.closed)
        return receipt

    def _read(self) -> Interval:
        with self.reader() as connection:
            return self.binding.read(connection)

    def _step(self, work: Work) -> Progress:
        self.binding.check()
        item = work.item
        trigger = work.trigger
        if (
            (self.binding.intake is None) != (work.parent is None)
            or item.window != self.binding.window
            or item.intent != trigger.intent
            or item.lane != trigger.lane
            or item.previous != trigger.predecessor
            or item.result != trigger.proof
        ):
            raise Unsettled()
        view = self._read()
        marker = self.directory / (work.key + ".offer")
        if not marker.exists():
            if self.current(trigger, view) is not True:
                raise Unsettled()
            work.check_predecessor(self._check_prior_cycle(item.ordinal, view))
            trigger.validate(self.binding, view, item, self.now())
            # Create exclusively before the only possible write. A torn
            # marker blocks this slot. It never authorizes a new attempt.
            sealed = work.proof(self.binding).encode("ascii")
            # Validation and sealing can consume the remaining write window.
            # The original ticket is bounded by the task and its original lease.
            until = item.evidence.manifest.assignment.ticket.until
            if self.marker_room is not None and self.marker_room(until) is not True:
                raise Unsettled()
            with marker.open("xb") as f:
                f.write(sealed)
                f.flush()
                os.fsync(f.fileno())
            try:
                with self.writer() as connection:
                    if self.current(trigger, view) is not True:
                        raise Unsettled()
                    offer(connection, self.binding, trigger, view, item, self.now())
            except Exception:
                # Only an exact match on a fresh connection can resolve a
                # missing commit acknowledgement, including process restart.
                return self._recover(work, marker)
            return self._recover(work, marker)
        return self._status(work, marker, view)

    def _recover(self, work: Work, marker: Path) -> Progress:
        return self._status(work, marker, self._read())

    def _status(self, work: Work, marker: Path, view: Interval) -> Progress:
        expected = work.proof(self.binding).encode("ascii")
        if marker.read_bytes() != expected or not view.history:
            raise Unsettled()
        last: Entry = view.history[-1]
        before = view.model_copy(
            update={"history": view.history[:-1], "withdrawn": False, "stopped": False}
        )
        if (
            last.cycle != self.binding.cycle
            or last.ordinal != work.item.ordinal
            or last.observation != work.observation
            or last.lane != work.trigger.lane
            or last.expires != work.item.evidence.manifest.order.deadline
            or before.commitment != work.trigger.before
        ):
            raise Unsettled()
        at = self.now()
        require_utc(at)
        state: Literal["offered", "settling", "verify", "stopped"]
        if last.closed:
            # Not a business pass. Independent task and usage verification
            # still runs after revocation and beyond the issuance deadline.
            state = "verify"
        elif (
            view.stopped
            or view.withdrawn
            or at >= min(last.expires, work.trigger.until, view.deadline)
            or last.search_failed is True
        ):
            state = "stopped"
        elif self.current(work.trigger, view) is not True:
            # Client confirmation can close this row during the fresh task
            # check. Only recheck the original proof for final accounting.
            state = "stopped"
            if self.binding.intake is not None:
                latest = self._read()
                if (
                    not latest.stopped
                    and not latest.withdrawn
                    and latest.history
                    and latest.history[-1].closed
                    and latest.history[-1].delivered is True
                ):
                    return self._status(work, marker, latest)
        elif last.claimed:
            state = "settling"
        else:
            state = "offered"
        return Progress(state, work.observation, view.commitment, *view.reserved)

    def advance(self, work: Work) -> Progress:
        """Never issue a business permit on the basis of this return value."""
        try:
            return self._step(work)
        except Exception:
            pass
        raise Unsettled()
