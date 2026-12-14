"""Independent recovery decisions for one controlled study.

Only the host's read-only snapshot can back off automatically. A new window
requires closed predecessors, a new registration and independent permissions.
Neither mechanism can repeat a source permit, model call or database write.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from time import monotonic, sleep
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import require_utc

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_admission import Registration
from .experiment_sources import schedule

type Count = Annotated[int, Field(strict=True, ge=0)]
type Fault = Literal["transient", "deterministic", "integrity", "permission", "unknown"]
LOG = logging.getLogger(__name__)


def classify(error: Exception, *, read_only: bool) -> Fault:
    """No driver text, URLs or request parameters in diagnostic records."""
    if isinstance(error, PermissionError):
        return "permission"
    if isinstance(error, DBAPIError):
        state = getattr(error.orig, "sqlstate", None)
        if state in ("42501", "28P01", "28000"):
            return "permission"
        if state in ("23505", "23503", "23514", "23502"):
            return "integrity"
        if read_only and state in ("08001", "08006", "57P03", "40001", "40P01"):
            return "transient"
    if read_only and isinstance(error, (ConnectionError, TimeoutError)):
        return "transient"
    if isinstance(error, ValueError):
        return "deterministic"
    return "unknown"


def observe[T](
    frames: Callable[[], T],
    current: Callable[[], None],
    remaining: Callable[[], float],
    seconds: int,
) -> T:
    """Retry a fresh read transaction only, with an elapsed-time budget."""
    if type(seconds) is not int or not 0 < seconds <= 30:
        raise ValueError("Invalid observation allowance.")
    limit = monotonic() + seconds
    delay = 0.25
    while True:
        current()
        if remaining() <= 0 or monotonic() >= limit:
            raise TimeoutError("Observation expired.")
        try:
            result = frames()
        except Exception as exc:
            fault = classify(exc, read_only=True)
            if fault != "transient" or min(remaining(), limit - monotonic()) <= delay:
                LOG.info("study observation stopped category=%s", fault)
                raise
            LOG.info("study observation deferred seconds=%s", delay)
            sleep(delay)
            delay = min(4.0, delay * 2)
        else:
            current()
            return result


class Contacts(Frozen):
    """Cumulative use. Charge a started IGDB cycle its entire cleanup allowance."""

    groups: Count
    business: Count
    verification: Count
    total: Count

    @model_validator(mode="after")
    def sufficient(self) -> Self:
        if self.groups > self.business or self.total != (
            3 * self.groups + self.business + self.verification
        ):
            raise ValueError("Missing source usage.")
        return self


class Closure(Frozen):
    """Restricted attestation from independent reconciliation, never a ticket."""

    lineage: Hash
    study: UUID
    seal: Hash
    readback: Hash
    opened: datetime
    stopped: datetime
    withdrawn: bool = Field(strict=True)
    fault: Fault | Literal["missing-projection"]
    usage: Contacts
    verified: tuple[Hash, ...] = ()
    retained: Count
    dispatches: Count
    posted: Count
    reserved: Count
    assessed: Count
    unknown: Count
    reusable: bool = Field(strict=True)
    # An expired source projection is evidence, not a cross-ticket permit.
    completed_inputs: Count


def lineage(reg: Registration) -> str:
    """Keep the sample order, owner, cohort, study design and spend limits."""
    rules = reg.order.rules
    return digest(
        [
            "paired-continuation-v1",
            str(reg.order.owner),
            str(reg.trial),
            [(t.title, t.steam) for t in reg.targets],
            # Time and build belong to each independently sealed window.
            rules.model_dump(
                mode="json",
                exclude={"study", "control", "candidate", "max_seconds"},
            ),
            reg.order.quote,
            reg.budget.model_dump(
                mode="json",
                exclude={"owner", "study", "samples", "scope", "approval", "daily"},
            ),
            reg.budget.daily.nano if reg.budget.daily else None,
        ]
    )


class Recovery(Frozen):
    """Approved limits are supplied by custody independently of registration."""

    version: Literal["paired-recovery-v1"]
    seal: Hash
    decision: Hash
    history: tuple[Closure, ...] = Field(repr=False)
    ledger: Hash
    maximum: Contacts
    verification: Count
    correction: Hash | None
    validation: Hash | None
    read_seconds: int = Field(strict=True, ge=0, le=30)
    window_seconds: int = Field(strict=True, gt=0, le=32400)
    lane_seconds: int = Field(strict=True, gt=0, le=10800)

    @staticmethod
    def inventory(history: tuple[Closure, ...]) -> str:
        return digest([prior.model_dump(mode="json") for prior in history])

    def review_history(self, reg: Registration) -> None:
        """Check provenance and exposure for both kinds of recovery planning."""
        order = reg.order
        notices = [t.notice for t in reg.targets if t.notice is not None]
        if (
            type(self).model_validate_json(self.model_dump_json()) != self
            or len({n.receipt for n in notices}) != len(notices)
            or not self.history
            and not notices
            or self.seal != reg.seal
            or self.decision != order.approval
            or self.ledger != self.inventory(self.history)
            or order.rules.max_seconds > self.lane_seconds
            or order.closes - order.opens > timedelta(seconds=self.window_seconds)
        ):
            raise ValueError("Unverified recovery plan.")
        seen = {self.seal, self.ledger, self.decision, "0" * 64}
        studies = {order.rules.study}
        cohort = lineage(reg)
        previous: datetime | None = None
        verified: set[str] = set()
        for prior in self.history:
            require_utc(prior.opened)
            require_utc(prior.stopped)
            if (
                prior.lineage != cohort
                or not prior.study.int
                or prior.study in studies
                or prior.seal == prior.readback
                or seen.intersection((prior.seal, prior.readback))
                or not prior.withdrawn
                or not prior.opened < prior.stopped <= order.opens
                or previous is not None
                and prior.opened < previous
                or prior.retained > prior.usage.business
                or (prior.reusable and not prior.retained)
                or prior.completed_inputs
                or prior.dispatches
                or prior.posted
                or prior.reserved
                or prior.assessed
                or prior.unknown
                or len(prior.verified) != len(set(prior.verified))
                or len(prior.verified) > prior.usage.verification
                or verified.intersection(prior.verified)
                or prior.fault
                not in ("transient", "deterministic", "missing-projection")
                or prior.fault == "missing-projection"
                and (prior.retained or not prior.usage.groups)
            ):
                raise ValueError("Reconcile previous window before proceeding.")
            previous = prior.stopped
            seen.update((prior.seal, prior.readback))
            studies.add(prior.study)
            verified.update(prior.verified)
        if self.verification != sum(
            n.verification_count for n in notices if n.receipt not in verified
        ):
            raise ValueError("Unaccounted verification.")
        if any(prior.fault != "transient" for prior in self.history):
            if (
                not self.correction
                or not self.validation
                or self.correction == self.validation
                or seen.intersection((self.correction, self.validation))
            ):
                raise ValueError("Independent correction and verification required.")

    def require(self, reg: Registration) -> Contacts:
        """The original host accepts only a fresh path without transfers."""
        self.review_history(reg)
        if any(prior.reusable for prior in self.history):
            raise ValueError("A transfer requires independent requalification.")
        path = schedule(reg.order.rules.maximum_comparisons)
        count = len(reg.targets)
        cycles = sum(c.stage == "token" for c in path) * count
        groups = sum(p.usage.groups for p in self.history) + cycles
        business = sum(p.usage.business for p in self.history) + (
            len(path) * count - 3 * cycles
        )
        checks = self.verification + sum(p.usage.verification for p in self.history)
        total = business + groups * 3 + checks
        if (
            groups > self.maximum.groups
            or business > self.maximum.business
            or checks > self.maximum.verification
            or total > self.maximum.total
        ):
            raise ValueError("Cumulative source capacity exceeded.")
        return Contacts(
            groups=groups, business=business, verification=checks, total=total
        )
