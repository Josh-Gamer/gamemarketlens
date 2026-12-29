"""Compose the reviewed standing scheduler with one authenticated task monitor.

The protected launcher supplies the stopped ledger, independent opening, review
pins, live role checks and original first-cycle audit. No enrollment, credential
lookup, provider call or operation is started by creating this schedule.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_monitor import Outcome, Pending
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.api.bff_standing_watch import (
    PriorDelivery,
    Transaction,
    Watch,
    Work,
)
from game_market_intel.storage.postgresql.standing_history import Entry, Interval

from . import standing_tasks
from .standing_control import Intent, Verified
from .standing_enrolment import Admission
from .standing_inventory import Lane, Phase, Target, Unobserved
from .standing_offer import Composer
from .standing_render import Plan
from .standing_session import ClientReceiver, EventTask, Review, Scheduler

if TYPE_CHECKING:
    from datetime import datetime

    from game_market_intel.api.bff_profile_models import ProfileRequest
    from game_market_intel.api.bff_standing_result import NameResult
    from game_market_intel.storage.postgresql.research_trial_configuration import (
        TrialSourceUse,
    )


@dataclass(frozen=True, slots=True, repr=False)
class Cycle:
    """First execution and restart require the same independently sealed cuts."""

    admission: Admission
    reviewed: str
    previous: Interval
    opening: Interval
    watch: Watch
    allowed: Callable[[Intent, Interval], bool]

    def bind_profiles(
        self,
        *,
        audit: Callable[[standing_tasks.Task], AuditReceipt | None],
        client: Callable[
            [standing_tasks.Task, standing_tasks.Task],
            tuple[NameResult, ProfileRequest, str, datetime] | None,
        ],
        eligibility: Callable[[int], tuple[ProfileRequest, TrialSourceUse] | None],
    ) -> Cycle:
        """Add choice evidence without replacing the launcher's live policy."""
        if (
            not self._profile_pairs()
            or isinstance(self.allowed, standing_tasks.ProfileChoices)
            or not all(callable(f) for f in (self.allowed, audit, client, eligibility))
        ):
            raise Unobserved()
        choices = standing_tasks.ProfileChoices(
            self.watch, self.allowed, audit, client, eligibility
        )
        return replace(self, allowed=choices)

    def _profile_pairs(self) -> bool:
        b = self.admission.binding
        return (
            b.cycle == 2
            and set(b.window.uses) == {"name", "profile"}
            and b.window.turns == 4
        )

    def _bound(self) -> bool:
        if not self._profile_pairs():
            return True
        b = self.admission.binding
        return (
            b == self.watch.binding
            and b.window.uses == ("name", "profile")
            and b.intake is not None
            and b.client_delivery
            and b.window.period_seconds == 600
            and type(self.allowed) is standing_tasks.ProfileChoices
            and self.allowed.watch is self.watch
        )

    def _rows(self, view: Interval) -> tuple[Entry, ...]:
        if self.watch.binding != self.admission.binding:
            raise Unobserved()
        return self.admission.activity(
            self.previous, self.opening, view, self.reviewed, self.watch.now()
        )

    def predecessor(
        self, binding: Installation, view: Interval
    ) -> AuditReceipt | PriorDelivery:
        if binding != self.watch.binding or self._rows(view):
            raise Unobserved()
        prior = self.admission.prior
        if prior is not None and prior.verified:
            last = prior.verified[-1]
            if last.intent.lane in ("identity", "prepared"):
                return prior.delivery(self.previous, binding, view)
            return last.result.receipt
        # An empty second cycle leaves the original first-round predecessor.
        if self.watch.prior_audit is None:
            raise Unobserved()
        return self.watch.prior_audit(binding, view)

    def authorized(self, intent: Intent, view: Interval) -> bool:
        """Bind an offer to the original head even while its last row changes."""
        return self._bound() and self._allowed(intent, view, self._rows(view))

    def _allowed(self, intent: Intent, view: Interval, rows: tuple[Entry, ...]) -> bool:
        intent.key(self.watch.binding)
        if rows and len(rows) == intent.ordinal:
            row = rows[-1]
            if row.lane != intent.lane or row.closed or self.watch.now() >= row.expires:
                return False
            before = view.model_copy(update={"history": view.history[:-1]})
        elif len(rows) + 1 == intent.ordinal:
            if view.next_slot(intent.lane, self.watch.now()) != intent.ordinal:
                return False
            before = view
        else:
            return False
        return intent.ledger == before.commitment and self.allowed(intent, view) is True

    def active(self, target: Target, lane: Lane, job: str, phase: Phase) -> bool:
        """Recheck the receiver task before spending each deployment observation."""
        if (
            not self._bound()
            or target != self.admission.target
            or phase not in ("before", "after")
        ):
            return False
        watch = self.watch
        b = watch.binding
        with watch.reader() as c:
            view = b.read(c)
            count = len(view.history) - len(self.opening.history)
            last = view.history[-1] if count > 0 else None
            closing = phase == "after"
            if closing and (last is None or not last.closed):
                return False
            ongoing = last is not None and not last.closed
            n = count if closing or ongoing else count + 1
            if not 1 <= n <= b.window.turns:
                return False
            task = standing_tasks.read(c, b, n)
        rows = self._rows(view)
        if task is None or task.lane != lane or task.ordinal != n:
            return False
        before = view
        if closing or ongoing:
            if last is None or last.lane != lane or last.expires > task.deadline:
                return False
            before = view.model_copy(update={"history": view.history[:-1]})
        intent = Intent(
            task.parent, task.login, task.intent, lane, n, before.commitment
        )
        if intent.key(b) != job:
            return False
        if closing:
            return (
                last is not None
                and last.delivered is True
                and task.observation == last.observation
                and task.received is not None
                and task.received <= watch.now()
                and task.received < last.expires
                and self.allowed(intent, view) is True
            )
        return (
            task.received is None
            and task.submitted <= watch.now() < task.deadline
            and self._allowed(intent, view, rows)
            and watch.now() < task.deadline
        )

    def schedule(
        self,
        *,
        owner: Transaction,
        directory: Path,
        review: Review,
        key_binding: bytes,
        trusted: Callable[[Plan], bool],
        compose: Composer,
        record: Callable[[EventTask, Pending | Verified], None],
        product_reader: Callable[[Work], Outcome | None] | None = None,
    ) -> Scheduler:
        """Require original product evidence for legacy identity and preview lanes."""
        # A dynamically assembled launcher can supply the wrong callback.
        transactions: tuple[object, ...] = (owner, self.watch.reader, self.watch.writer)
        if product_reader is not None and product_reader in transactions:
            raise Unobserved()
        if (
            not self._bound()
            or self._rows(self.opening)
            or type(compose) is not Composer
            or (self.admission.prior is None or not self.admission.prior.verified)
            and not callable(self.watch.prior_audit)
            or not callable(self.allowed)
        ):
            raise Unobserved()
        markers = self.watch.directory
        if directory.is_relative_to(markers) or markers.is_relative_to(directory):
            raise Unobserved()
        watch = replace(self.watch, prior_audit=self.predecessor)
        receiver = ClientReceiver(watch=watch, owner=owner, other=product_reader)
        plan = Plan(
            self.admission.target, directory, review.pin(), self.active, watch.now
        )
        review.check(plan, watch.now())
        if trusted(plan) is not True:
            raise Unobserved()
        intake = receiver.intake(plan)
        with watch.reader() as c:
            latest = watch.binding.read(c)
        self._rows(latest)
        return Scheduler(
            plan,
            review,
            key_binding,
            trusted,
            self.authorized,
            compose,
            _deny,
            intake,
            record,
        )


def _deny(event: EventTask, work: Work) -> Work:
    # A ClientReceiver must always use the durable standing checkpoint.
    raise Unobserved()
