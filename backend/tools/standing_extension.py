"""Independent, read-only checks for one time-only extension of a closed first cycle.

Pass the trusted review pin, original timestamps, current database clock and
intervals read under their own scope/registration. Database uniqueness,
transactional installation and separate business admission remain mandatory.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import Denied
from tools.database_intake_rule import Amendment
from tools.database_plan import checksum, digest

_WEEK = timedelta(days=7)


def _timestamps(*values: datetime) -> None:
    try:
        for value in values:
            require_utc(value)
    except ValueError:
        raise Denied from None


def _distinct(*pins: str) -> None:
    if not all(type(p) is str and checksum(p) for p in pins):
        raise Denied
    if len(set(pins)) != len(pins):
        raise Denied


def _interval(view: Interval) -> None:
    # Revalidate even frozen objects. A model_copy update bypasses validation.
    try:
        if type(view) is Interval and view == Interval.model_validate_json(
            view.model_dump_json(warnings="error")
        ):
            return
    except (TypeError, ValueError):
        pass
    raise Denied


@dataclass(frozen=True, slots=True, repr=False)
class Renewal:
    """The independently read row. Its insertion time proves no prior approval."""

    original: str
    evidence: str
    approved: datetime
    until_at: datetime
    recorded: datetime


@dataclass(frozen=True, slots=True, repr=False)
class Extension:
    """Keep the independently preserved SC135 proof separate from recomputation."""

    amendment: Amendment
    supplement: str
    accepted: datetime
    sealed: datetime
    approved: datetime
    until_at: datetime
    ceiling: datetime
    authority: str
    security: str
    compatibility: str
    origin: UUID
    trial: UUID

    @property
    def evidence(self) -> str:
        first = self.amendment
        return digest(
            (
                "standing-time-extension-v1",
                first.original,
                str(first.registration),
                str(self.origin),
                str(self.trial),
                first.pin,
                self.supplement,
                self.accepted.isoformat(),
                self.sealed.isoformat(),
                first.previous.ends.isoformat(),
                self.approved.isoformat(),
                self.until_at.isoformat(),
                self.ceiling.isoformat(),
                self.authority,
                self.security,
                self.compatibility,
                first.previous.reserved,
                first.remainder(),
                (2, 3),
            )
        )

    def check(self, reviewed: str, now: datetime) -> None:
        """Recheck the old decision at approval and the new bounds at this cut."""
        _timestamps(self.accepted, self.sealed, self.approved, self.until_at)
        _timestamps(self.ceiling, now)
        first = self.amendment
        if (
            type(first) is not Amendment
            or type(self.origin) is not UUID
            or type(self.trial) is not UUID
            or not self.origin.int
            or not self.trial.int
            or len({self.trial, self.origin, first.owner, first.registration}) != 4
        ):
            raise Denied
        prior = first.previous
        _interval(prior)
        _distinct(
            first.application,
            first.original,
            first.decision,
            first.study,
            first.gap,
            first.authority,
            first.security,
            first.compatibility,
            self.supplement,
            self.authority,
            self.security,
            self.compatibility,
            reviewed,
        )
        # Amendment.check binds the entire original registration, history and
        # ceilings and requires approval strictly before the original end.
        first.check(self.supplement, self.approved)
        if (
            not self.accepted <= self.sealed <= self.approved <= now < self.until_at
            or not self.sealed < prior.deadline <= prior.ends < self.until_at
            or any(row.expires <= self.sealed for row in prior.history)
            or prior.ends - self.sealed > _WEEK
            or self.until_at - self.accepted > 2 * _WEEK
            or self.until_at - prior.ends > _WEEK
            or self.until_at > self.ceiling
            or reviewed != self.evidence
        ):
            raise Denied

    def before_install(self, reviewed: str, latest: Interval, now: datetime) -> None:
        """Require a fresh read of the exact stopped, unwithdrawn original."""
        self.check(reviewed, now)
        _interval(latest)
        if latest != self.amendment.previous:
            raise Denied

    def readback(self, record: Renewal, now: datetime) -> None:
        """Verify the one persisted extension before any later enrolment."""
        if type(record) is not Renewal:
            raise Denied
        self.check(record.evidence, now)
        _timestamps(record.approved, record.until_at, record.recorded)
        if (
            record.original != self.amendment.original
            or record.approved != self.approved
            or record.until_at != self.until_at
            or not self.approved <= record.recorded <= now
        ):
            raise Denied

    def before_enrol(
        self,
        record: Renewal,
        previous: Interval,
        approval: str,
        now: datetime,
        *,
        cycle: int,
        starts: datetime,
        deadline: datetime,
        previous_approval: str | None = None,
        second: Interval | None = None,
        third: Interval | None = None,
        fourth: Interval | None = None,
        fifth: Interval | None = None,
        sixth: Interval | None = None,
        seventh: Interval | None = None,
        eighth: Interval | None = None,
        ninth: Interval | None = None,
        tenth: Interval | None = None,
        tail: tuple[Interval, ...] = (),
    ) -> tuple[tuple[int, int], tuple[int, int]]:
        """Reconcile the proposed scope against the stopped predecessor.

        The normal balance and untouched recovery reserve do not certify
        independent deployment GET usage or authorize the next task.
        """
        earlier = (second, third, fourth, fifth, sixth, seventh, eighth, ninth, tenth)
        if type(tail) is not tuple or tail or any(cut is not None for cut in earlier):
            raise Denied
        self.readback(record, now)
        _interval(previous)
        _timestamps(starts, deadline)
        first = self.amendment
        original = first.previous
        earliest = max(record.recorded, original.ends)
        pins = (
            first.decision,
            first.application,
            first.study,
            first.gap,
            self.supplement,
            record.evidence,
            self.authority,
            self.security,
            self.compatibility,
        )
        _distinct(approval, *pins)
        if (
            type(cycle) is not int
            or cycle not in (2, 3)
            or cycle != previous.cycle + 1
            or not previous.stopped
            or previous.withdrawn
            or not earliest <= starts <= now < deadline <= self.until_at
            or deadline - starts > timedelta(hours=3)
            or any(row.expires > deadline for row in previous.history)
        ):
            raise Denied
        if cycle == 2:
            if previous != original or previous_approval is not None:
                raise Denied
        else:
            if previous_approval is None:
                raise Denied
            _distinct(previous_approval, approval, *pins)
            prefix = len(original.history)
            if (
                previous.ends != self.until_at
                or previous.deadline <= earliest
                or previous.supplement != self.supplement
                or previous.approval != previous_approval
                or previous.history[:prefix] != original.history
            ):
                raise Denied
            for row in previous.history[prefix:]:
                # Preserve expired, unused offers for accounting only, as in
                # Interval.next_slot. A claimed offer always needs settlement.
                if (
                    row.cycle != 2
                    or row.expires <= earliest
                    or not (row.closed or not row.claimed and row.expires <= starts)
                ):
                    raise Denied

        (normal_http, normal_bytes), recovery = first.remainder()
        original_http, original_bytes = original.reserved
        used_http, used_bytes = previous.reserved
        remaining = (
            normal_http + original_http - used_http,
            normal_bytes + original_bytes - used_bytes,
        )
        if min(remaining) < 0:
            raise Denied
        return remaining, recovery

    def confirm(
        self,
        record: Renewal,
        previous: Interval,
        installed: Interval,
        approval: str,
        now: datetime,
        *,
        cycle: int,
        starts: datetime,
        deadline: datetime,
        previous_approval: str | None = None,
        second: Interval | None = None,
        third: Interval | None = None,
        fourth: Interval | None = None,
        fifth: Interval | None = None,
        sixth: Interval | None = None,
        seventh: Interval | None = None,
        eighth: Interval | None = None,
        ninth: Interval | None = None,
        tenth: Interval | None = None,
        tail: tuple[Interval, ...] = (),
    ) -> tuple[tuple[int, int], tuple[int, int]]:
        """Recheck at the fresh readback time, then compare the actual interval.

        Bind starts to the independently verified scope. The interval receipt
        exposes its deadline but omits its start. Never derive either from now.
        """
        balance = self.before_enrol(
            record,
            previous,
            approval,
            now,
            cycle=cycle,
            starts=starts,
            deadline=deadline,
            previous_approval=previous_approval,
            second=second,
            third=third,
            fourth=fourth,
            fifth=fifth,
            sixth=sixth,
            seventh=seventh,
            eighth=eighth,
            ninth=ninth,
            tenth=tenth,
            tail=tail,
        )
        _interval(installed)
        if (
            installed.cycle != cycle
            or installed.withdrawn
            or installed.stopped
            or installed.ends != self.until_at
            or installed.deadline != deadline
            or installed.supplement != self.supplement
            or installed.approval != approval
            or installed.history != previous.history
        ):
            raise Denied
        return balance
