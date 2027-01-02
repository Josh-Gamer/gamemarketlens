"""Pair independent deployment cuts with the Operator and Owner readbacks.

Runs in the protected local observer. The scheduler authenticates the parent,
login and lane before supplying an intent. It must preserve the original Work
across wakeups. Nothing here can call a business provider or grant a window.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.api.bff_standing_audit import AUDITED, Lane
from game_market_intel.api.bff_standing_lanes import LANES, WRITE_MARGIN
from game_market_intel.api.bff_standing_monitor import Checked, Monitor, Pending
from game_market_intel.api.bff_standing_observer import Installation, Trigger
from game_market_intel.api.bff_standing_watch import Work
from game_market_intel.api.bff_trial_identity import IGDB_SOURCE_SECONDS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_quiescence import Observation, Population
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled

from . import standing_tasks
from .database_diagnostics import Denied
from .standing_inventory import (
    Evidence,
    Phase,
    Target,
    Unobserved,
    _pin,
)
from .standing_observation import CONTINUATION, budget
from .standing_render import Plan, Reader

_RESERVES = ("access_ticket_reserve", "access_tx_reserve")
_READ_ERRORS = (Denied, TimeoutError, Unobserved)


def _access_cause(error: BaseException) -> tuple[str, str] | None:
    """Keep only a marked read guard and its own type, never wrapper text."""
    first = None
    current: BaseException | None = error
    for _ in range(6):
        if current is None:
            return first
        if any(type(current) is cls for cls in _READ_ERRORS):
            fields = vars(current)
            code = fields.get("code", fields.get("gml_rule"))
            rule = fields.get("gml_rule", code)
            if type(code) is str and type(rule) is str and code == rule in _RESERVES:
                first = code, type(current).__name__
        # Ignore implicit context. Only inspect the built-in cause slot.
        current = vars(BaseException)["__cause__"].__get__(current)
    return first if current is None else None


def verify_cut(
    b: Installation, cut: Evidence, population: Population, observed: Observation
) -> None:
    """A fenced acknowledgement can only cover an already observed deployment."""
    if (
        population.inventory != cut.proof
        or population.application != b.application
        or len(population.members) != 1
        or population.members[0].deployment != digest(b.build)
        or len(observed.acknowledgements) != 1
        or observed.acknowledgements[0].state != "fenced"
        or not b.window.starts
        <= observed.starts
        <= cut.sampled
        <= cut.through
        <= observed.acknowledgements[0].observed
        <= observed.through
    ):
        raise Unobserved()


@dataclass(frozen=True, repr=False)
class Intent:
    """Only the authenticated, purpose-bound digest reaches this observer."""

    parent: UUID
    login: str
    intent: str
    lane: Lane
    ordinal: int
    ledger: str

    def key(self, b: Installation) -> str:
        if (
            type(self.parent) is not UUID
            or not self.parent.int
            or not all(_pin(v) for v in (self.login, self.intent, self.ledger))
            or len({self.login, self.intent, self.ledger}) != 3
            or self.lane not in AUDITED
            or LANES[self.lane] not in b.window.uses
            or type(self.ordinal) is not int
            or not 1 <= self.ordinal <= b.window.turns
        ):
            raise Unobserved()
        return digest(
            [
                "standing-parent-v1",
                b.boot,
                b.window.permission,
                str(self.parent),
                self.login,
                self.intent,
                self.lane,
                self.ordinal,
                self.ledger,
            ]
        )


@dataclass(frozen=True, repr=False)
class Verified:
    """A checked business outcome and two independent observations. No grant."""

    intent: Intent
    work: Work
    result: Checked
    opening: Evidence
    closing: Evidence

    @property
    def seal(self) -> str:
        return digest(
            [
                "standing-verified-v1",
                self.result.seal,
                self.opening.proof,
                self.closing.proof,
            ]
        )


# A receipt for this synchronous Reader.current call only. No previous
# approval can satisfy a new call or survive a failure.
_observed: ContextVar[list[tuple[object, Intent, Interval, bool]] | None] = ContextVar(
    "standing_opening_approval", default=None
)


@dataclass(frozen=True, slots=True, repr=False)
class OpeningAuthority:
    """The bound reader must invoke this same authority during its check."""

    plan: Plan
    opening: Interval
    authorize: Callable[[Intent, Interval], bool]

    def __call__(self, intent: Intent, view: Interval) -> bool:
        granted = self.authorize(intent, view) is True
        seen = _observed.get()
        if seen is not None:
            seen.append((self, intent, view, granted))
        return granted

    @contextmanager
    def proof(self, intent: Intent, view: Interval) -> Iterator[None]:
        if _observed.get() is not None:
            raise Unobserved()
        seen: list[tuple[object, Intent, Interval, bool]] = []
        token = _observed.set(seen)
        try:
            yield
            if (
                len(seen) != 1
                or seen[0][0] is not self
                or type(seen[0][1]) is not Intent
                or type(seen[0][1].ordinal) is not int
                or seen[0][2] is not self.opening
                or seen[0][1:] != (intent, view, True)
            ):
                raise Unobserved()
        finally:
            _observed.reset(token)
            seen.clear()


@dataclass(frozen=True, repr=False)
class Controller:
    """Require a fresh paired approval at each observation boundary."""

    monitor: Monitor
    reader: Reader
    authorized: Callable[[Intent, Interval], bool]

    @contextmanager
    def _boundary(self, intent: Intent, view: Interval) -> Iterator[bool]:
        auth = self.authorized
        if (
            type(auth) is OpeningAuthority
            and intent.ordinal == 1
            and intent.lane == "name"
            and view == auth.opening
        ):
            if type(self.reader) is not Reader or self.reader.plan is not auth.plan:
                raise Unobserved()
            with self.reader.witnessing(lambda: auth.proof(intent, view)):
                yield True
        else:
            yield False

    def _live(self, lane: Lane, key: str, phase: Phase) -> bool:
        if type(self.reader) is Reader:
            return self.reader.require_current(lane, key, phase)
        return self.reader.current(lane, key, phase)

    def _before(self, intent: Intent, view: Interval, key: str) -> bool:
        with self._boundary(intent, view) as paired:
            return (paired or self.authorized(intent, view) is True) and self._live(
                intent.lane, key, "before"
            )

    def _target(self) -> tuple[Installation, Target]:
        watch = self.monitor.watch
        b = watch.binding
        b.check()
        t = self.reader.plan.target
        if (t.decision, t.cycle, t.scope, t.boot, t.build, t.start, t.until) != (
            b.window.authorization,
            b.cycle,
            b.window.permission,
            b.boot,
            b.build,
            b.window.starts,
            b.window.ends,
        ) or watch.directory.resolve() == self.reader.plan.directory.resolve():
            raise Unobserved()
        return b, t

    def next_intent(self, *, ledger: str | None = None) -> Intent | None:
        """Read the next submitted slot. Never infer a task from a free quota."""
        candidate = self._candidate(ledger=ledger)
        return candidate[0] if candidate else None

    @staticmethod
    def _start_limit(b: Installation, deadline: datetime, lease: datetime) -> datetime:
        margin = IGDB_SOURCE_SECONDS
        if budget(b.cycle) is CONTINUATION:
            margin = max(margin, WRITE_MARGIN)
        return min(deadline, lease) - timedelta(seconds=margin)

    def _candidate(
        self,
        sampled: datetime | None = None,
        *,
        ledger: str | None = None,
    ) -> tuple[Intent, datetime] | None:
        """Bind the latest start to this task and this lease, including slow checks."""
        phase = "binding"
        try:
            b, _ = self._target()
            phase = "reader"
            with self.monitor.watch.reader() as conn:
                phase = "history"
                view = b.read(conn)
                rows = tuple(row for row in view.history if row.cycle == b.cycle)
                if b.intake is None:
                    raise Unobserved()
                pending = any(not row.closed for row in rows)
                if len(rows) == b.window.turns and not pending:
                    if ledger is None:
                        return None
                    phase = "cycle_complete"
                    raise Unobserved()
                if ledger is not None and view.commitment != ledger:
                    phase = "ledger_changed"
                    raise Unobserved()
                if pending:
                    # Resolve an existing observation through its checkpoint.
                    raise Unobserved()
                n = 1 + len(rows)
                phase = "task"
                task = standing_tasks.read(conn, b, n)
                phase = "reader"
            if task is None:
                return None
            phase = "intent"
            intent = Intent(
                task.parent, task.login, task.intent, task.lane, n, view.commitment
            )
            intent.key(b)
            at = self.monitor.watch.now()
            phase = "eligibility"
            if task.received is not None:
                reason = "received"
            elif at < task.submitted:
                reason = "clock"
            elif at >= task.deadline:
                reason = "task_deadline"
            elif view.next_slot(intent.lane, at) != n:
                reason = "slot_changed"
            elif self.authorized(intent, view) is not True:
                reason = "authority"
            else:
                lease = b.window.lease_end(sampled or at)
                start_before = self._start_limit(b, task.deadline, lease)
                checked = self.monitor.watch.now()
                if at <= checked < start_before:
                    return intent, start_before
                if checked < at:
                    reason = "clock"
                elif task.deadline <= lease:
                    reason = "task_deadline"
                else:
                    reason = "lease_deadline"
            cause: tuple[str, str] | None = (reason, "Unobserved")
            stopped = Unobserved()
        except Exception as error:
            stopped = Unobserved.sanitized(error)
            cause = _access_cause(error)
            if cause is None:
                if isinstance(error, OSError) or (
                    isinstance(error, Unsettled) and error.read_reason == "read"
                ):
                    cause = ("read_failed", "Unobserved")
                elif isinstance(error, (Unsettled, Unobserved)):
                    cause = (phase, "Unobserved")
        if cause is not None:
            vars(stopped)["_queue_cause"] = cause
        raise stopped

    def _task(self, intent: Intent, work: Work, receipt: Checked | None = None) -> None:
        b = self.monitor.watch.binding
        if b.intake is None:
            return
        with self.monitor.watch.reader() as conn:
            task = standing_tasks.read(conn, b, intent.ordinal)
        until = work.item.evidence.manifest.order.deadline
        if (
            task is None
            or task.parent != intent.parent
            or task.login != intent.login
            or task.lane != intent.lane
            or task.intent != intent.intent
            or task.deadline < until
        ):
            raise Unobserved()
        if receipt is None:
            if (
                task.received is not None
                or not task.submitted <= self.monitor.watch.now() < until
            ):
                raise Unobserved()
            return
        result = receipt.receipt
        if (
            task.observation != work.observation
            or result.observation != work.observation
            or task.receipt != result.proof
            or task.received is None
            or not result.closed <= task.received < until
        ):
            raise Unobserved()

    def _count(self, view: Interval) -> int:
        # The first cycle used the dashboard. Every later, completed
        # observation consumes one paired GET before and another after.
        history = [v for v in view.history if v.cycle >= 2]
        if any(not v.closed for v in history):
            raise Unobserved()
        return len(history) * 2

    def _guard_cut(
        self, intent: Intent, phase: Phase, sequence: int, *, reserve: bool = False
    ) -> None:
        from .standing_checkpoint import guard_cut

        if self.monitor.watch.binding.client_delivery:
            guard_cut(
                self.monitor,
                self.reader.plan.target,
                intent,
                phase,
                sequence,
                reserve=reserve,
            )

    def _prior(self, intent: Intent, previous: Verified | None) -> Checked | None:
        if intent.ordinal == 1:
            if previous is not None:
                raise Unobserved()
            return None
        if previous is None or previous.intent.ordinal + 1 != intent.ordinal:
            raise Unobserved()
        prior = previous.intent
        key = prior.key(self.monitor.watch.binding)
        if (
            prior.parent == intent.parent
            or previous.result.parent != prior.parent
            or previous.result.marker != previous.work.proof(self.monitor.watch.binding)
            or previous.result.progress.ledger != intent.ledger
            or previous.opening != self.reader.recorded(prior.lane, key, "before")
            or previous.closing != self.reader.recorded(prior.lane, key, "after")
            or previous.closing.sequence != previous.opening.sequence + 1
            or previous.closing.sampled < previous.result.receipt.closed
        ):
            raise Unobserved()
        self._guard_cut(prior, "before", previous.opening.sequence)
        self._guard_cut(prior, "after", previous.closing.sequence)
        self._match(prior, previous.work, previous.opening)
        return previous.result

    def prepare(
        self,
        intent: Intent,
        compose: Callable[[Evidence], Work],
        previous: Verified | None = None,
    ) -> Work:
        """Take a cut once, before composing the actual signed observation."""
        try:
            b, t = self._target()
            watch = self.monitor.watch
            at = watch.now()
            t.check(at)
            key = intent.key(b)
            self._prior(intent, previous)
            # Read the opening ledger and its first task in one snapshot.
            # This classifies the task only. The paired authorization below
            # still requires both live readers before the exclusive claim.
            with watch.reader() as conn:
                view = b.read(conn)
                paired = (
                    type(self.authorized) is OpeningAuthority
                    and b.intake is not None
                    and intent.ordinal == 1
                    and intent.lane == "name"
                    and view == self.authorized.opening
                )
                first = standing_tasks.read(conn, b, 1) if paired else None
            if (
                view.commitment != intent.ledger
                or view.next_slot(intent.lane, at) != intent.ordinal
                or (not paired and not self._before(intent, view, key))
                or self.reader.recorded(intent.lane, key, "after") is not None
            ):
                raise Unobserved()
            evidence = self.reader.recorded(intent.lane, key, "before")
            spent = self._count(view)
            if self.reader.journal().debits() != spent + int(evidence is not None):
                raise Unobserved()
            # Resolve the previous scope before charging either deployment GET.
            prior = watch._check_prior_cycle(intent.ordinal, view)
            if b.intake is not None:
                sampled = evidence.sampled if evidence else at
                if paired:
                    now = watch.now()
                    if (
                        first is None
                        or any(row.cycle == b.cycle for row in view.history)
                        or first.received is not None
                        or not first.submitted <= now < first.deadline
                        or view.next_slot(intent.lane, now) != intent.ordinal
                        or Intent(
                            first.parent,
                            first.login,
                            first.intent,
                            first.lane,
                            first.ordinal,
                            view.commitment,
                        )
                        != intent
                    ):
                        raise Unobserved.refused("binding")
                    limit = self._start_limit(
                        b, first.deadline, b.window.lease_end(sampled)
                    )
                    if not at <= now < limit:
                        raise Unobserved.refused("turn")
                    # Reusing a completed cut has no claim to trigger a guard.
                    if evidence is not None and not self._before(intent, view, key):
                        raise Unobserved.refused("activity")
                else:
                    candidate = self._candidate(sampled)
                    if candidate is None or candidate[0] != intent:
                        raise Unobserved()
                    limit = candidate[1]
                if evidence is None:
                    with self._boundary(intent, view) as witnessed:
                        if paired != witnessed:
                            raise Unobserved.refused("binding")
                        evidence = self.reader.sample(
                            intent.lane,
                            key,
                            "before",
                            start_before=limit,
                            reserve=lambda: self._guard_cut(
                                intent, "before", spent + 1, reserve=True
                            ),
                        )
                # A complete pair stays on the journal even if its last
                # response arrived too late to compose a new offer.
                if watch.now() >= limit:
                    raise Unobserved.refused("turn")
            elif evidence is None:
                evidence = self.reader.sample(intent.lane, key, "before")
            if evidence.sequence != spent + 1 or not self._fresh(evidence):
                raise Unobserved()
            self._guard_cut(intent, "before", evidence.sequence)
            work = compose(evidence)
            work.check_predecessor(prior)
            self._match(intent, work, evidence)
            return work
        except Exception as error:
            stopped = Unobserved.sanitized(error)
        raise stopped

    def _fresh(self, evidence: Evidence) -> bool:
        return (
            evidence.through
            <= self.monitor.watch.now()
            < evidence.sampled
            + timedelta(seconds=budget(self.reader.plan.target.cycle).sample)
        )

    def _match(self, intent: Intent, work: Work, cut: Evidence) -> None:
        b = self.monitor.watch.binding
        release = work.item.evidence.manifest.clearance
        verify_cut(b, cut, release.population, release.observation)
        if (
            work.item.window != b.window
            or work.parent != (intent.parent if b.intake is not None else None)
            or work.item.ordinal != intent.ordinal
            or work.trigger.lane != intent.lane
            or work.trigger.intent != intent.intent
            or work.trigger.before != intent.ledger
        ):
            raise Unobserved()

    def advance(
        self, intent: Intent, work: Work, previous: Verified | None = None
    ) -> Pending | Verified:
        """Reconcile on a new event. Only a first offer requires a fresh cut."""
        try:
            b, _ = self._target()
            key = intent.key(b)
            # Existing markers enter Monitor's read-only recovery path. A lost
            # marker cannot lead to reissue without a verified predecessor.
            offered = (self.monitor.watch.directory / (work.key + ".offer")).exists()
            prior = None
            if not offered or b.client_delivery:
                checked = self._prior(intent, previous)
                if not offered:
                    prior = checked
            before = self.reader.recorded(intent.lane, key, "before")
            if before is None:
                raise Unobserved()
            self._guard_cut(intent, "before", before.sequence)
            self._match(intent, work, before)
            watch = self.monitor.watch

            def current(trigger: Trigger, view: Interval) -> bool:
                return (
                    trigger == work.trigger
                    and watch.current(trigger, view) is True
                    and self._before(intent, view, key)
                    and self.reader.recorded(intent.lane, key, "after") is None
                    and (
                        view.commitment != intent.ledger
                        or before.sequence == self._count(view) + 1
                        and self.reader.journal().debits() == before.sequence
                        and self._fresh(before)
                    )
                )

            if not (watch.directory / (work.key + ".offer")).exists():
                self._task(intent, work)
            monitor = replace(self.monitor, watch=replace(watch, current=current))
            state = monitor.advance(work, prior)
            if isinstance(state, Pending):
                return state
            if state.parent != intent.parent or state.receipt.closed < before.through:
                raise Unobserved()
            self._task(intent, work, state)
            after = self.reader.recorded(intent.lane, key, "after")
            if after is None:
                if (
                    state.receipt.withdrawn
                    or state.receipt.stopped
                    or watch.now() < state.receipt.closed
                    or not self._live(intent.lane, key, "after")
                ):
                    raise Unobserved()
                after = self.reader.sample(
                    intent.lane,
                    key,
                    "after",
                    reserve=lambda: self._guard_cut(
                        intent, "after", before.sequence + 1, reserve=True
                    ),
                )
            self._guard_cut(intent, "after", after.sequence)
            if (
                after.sequence != before.sequence + 1
                or after.sampled < state.receipt.closed
            ):
                raise Unobserved()
            with watch.reader() as conn:
                latest = b.read(conn)
            if (
                latest.commitment != state.progress.ledger
                or latest.withdrawn
                or latest.stopped
                or self._count(latest) != after.sequence
                or self.reader.journal().debits() != after.sequence
            ):
                raise Unobserved()
            return Verified(intent, work, state, before, after)
        except Exception as error:
            stopped = Unobserved.sanitized(error)
        raise stopped
