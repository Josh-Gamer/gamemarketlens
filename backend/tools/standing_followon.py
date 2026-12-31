"""Validate one further time-only amendment and its stopped predecessor.

The controller verifies the independently approved pin, original records and
fresh database cuts. SQL owns locking, unique registration and withdrawal.
This verifier issues no ticket and never changes a historical interval.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.storage.postgresql.standing_history import MAX_CYCLE, Interval
from tools.database_diagnostics import Denied
from tools.database_intake_rule import Amendment
from tools.database_plan import digest
from tools.standing_extension import (
    Extension,
    Renewal,
    _distinct,
    _interval,
    _timestamps,
)

type Balance = tuple[tuple[int, int], tuple[int, int]]

# Structural ceiling only. The reviewed grant and earlier deadlines still apply.
PAIR_INTERVAL = timedelta(minutes=100)


@dataclass(frozen=True, slots=True, repr=False, kw_only=True)
class FollowOnRecord(Renewal):
    """The second database row, linked to the immutable SC157 evidence."""

    # Require the complete independently read row, including nullable columns.
    singleton: bool
    predecessor: str
    previous_until: datetime
    decision: str
    ceiling: datetime
    first_cycle: int
    previous_approval: str | None


@dataclass(frozen=True, slots=True, repr=False)
class FollowOn:
    """Keep the old review intact. Supply every earlier applicable limit.

    ceiling is the earliest independent cutoff still in force. If SC157's
    ceiling included an independent restriction, carry it forward here.
    Per-task limits and deployment observations remain separate checks.
    """

    extension: Extension
    renewal: Renewal
    previous: Interval
    approved: datetime
    until_at: datetime
    ceiling: datetime
    authority: str
    security: str
    compatibility: str

    @property
    def amendment(self) -> Amendment:
        return self.extension.amendment

    @property
    def supplement(self) -> str:
        return self.extension.supplement

    @property
    def origin(self) -> UUID:
        return self.extension.origin

    @property
    def trial(self) -> UUID:
        return self.extension.trial

    @property
    def evidence(self) -> str:
        return digest(
            (
                "standing-time-followon-v1",
                self.renewal.original,
                self.renewal.evidence,
                self.renewal.recorded.isoformat(),
                self.renewal.until_at.isoformat(),
                self.previous.commitment,
                self.previous.cycle + 1,
                self.approved.isoformat(),
                self.until_at.isoformat(),
                self.ceiling.isoformat(),
                self.authority,
                self.security,
                self.compatibility,
            )
        )

    def _pins(self, *extra: str) -> None:
        first = self.amendment
        _distinct(
            first.original,
            first.application,
            first.decision,
            first.study,
            first.gap,
            first.authority,
            first.security,
            first.compatibility,
            self.supplement,
            self.extension.authority,
            self.extension.security,
            self.extension.compatibility,
            self.renewal.evidence,
            self.authority,
            self.security,
            self.compatibility,
            self.evidence,
            *extra,
        )

    def _second(
        self,
        view: Interval,
        earliest: datetime,
        ends: datetime,
        ceiling: datetime,
        at: datetime,
    ) -> None:
        """Check the second cycle under the time limits that issued it."""
        prefix = self.amendment.previous.history
        if (
            view.cycle != 2
            or not view.stopped
            or view.withdrawn
            or view.approval is None
            or view.supplement != self.supplement
            or view.ends != ends
            or not earliest < view.deadline <= min(ends, ceiling)
            or view.history[: len(prefix)] != prefix
        ):
            raise Denied
        self._pins(view.approval)
        for row in view.history[len(prefix) :]:
            if (
                row.cycle != 2
                or row.expires <= earliest
                or not (row.closed or not row.claimed and row.expires <= at)
            ):
                raise Denied

    def check(self, reviewed: str, now: datetime) -> None:
        if type(self.extension) is not Extension or type(self.renewal) is not Renewal:
            raise Denied
        _timestamps(self.approved, self.until_at, self.ceiling, now)
        # Prove SC157 was recorded and live at approval, even if a later
        # installation or restart occurs after its original cutoff.
        self.extension.readback(self.renewal, self.approved)
        _interval(self.previous)
        self._pins()
        if (
            type(reviewed) is not str
            or reviewed != self.evidence
            or self.until_at - self.renewal.until_at != timedelta(hours=336)
            or not self.approved <= now < min(self.until_at, self.ceiling)
        ):
            raise Denied
        first = self.amendment.previous
        if self.previous != first:
            self._second(
                self.previous,
                max(first.ends, self.renewal.recorded),
                self.renewal.until_at,
                self.extension.ceiling,
                now,
            )

    def before_install(self, reviewed: str, latest: Interval, now: datetime) -> None:
        """Compare the exact stopped scope freshly read under the migration lock."""
        self.check(reviewed, now)
        _interval(latest)
        if latest != self.previous:
            raise Denied

    def readback(self, record: Renewal, now: datetime) -> None:
        """Use the independently supplied reviewed pin before trusting this row."""
        if type(record) is not FollowOnRecord:
            raise Denied
        self.check(record.evidence, now)
        _timestamps(record.approved, record.until_at, record.recorded)
        _timestamps(record.previous_until, record.ceiling)
        if (
            record.singleton is not True
            or record.original != self.renewal.original
            or record.predecessor != self.renewal.evidence
            or record.previous_until != self.renewal.until_at
            or record.decision != self.amendment.decision
            or record.ceiling != self.ceiling
            or record.previous_approval != self.previous.approval
            or type(record.first_cycle) is not int
            or record.first_cycle != self.previous.cycle + 1
            or record.approved != self.approved
            or record.until_at != self.until_at
            or not self.approved <= record.recorded <= now
            or any(
                not row.claimed and row.expires > record.recorded
                for row in self.previous.history
            )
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
    ) -> Balance:
        self.readback(record, now)
        _timestamps(starts, deadline)
        _interval(previous)
        self._pins(approval)
        first = self.amendment.previous
        earliest = max(first.ends, record.recorded)
        limit = min(self.until_at, self.ceiling)
        if (
            type(cycle) is not int
            or not 2 <= cycle <= MAX_CYCLE
            or type(tail) is not tuple
            or len(tail) != max(0, cycle - 12)
        ):
            raise Denied
        slots = (second, third, fourth, fifth, sixth, seventh, eighth, ninth, tenth)
        earlier = (*slots, *tail)
        if (
            any(
                (cut is not None) != (n < cycle - 1) for n, cut in enumerate(earlier, 2)
            )
            or cycle != previous.cycle + 1
            or previous.cycle < self.previous.cycle
            or not earliest <= starts <= now < deadline <= limit
            or deadline - starts > timedelta(hours=3)
            or (cycle >= 11 and deadline - starts > PAIR_INTERVAL)
            or any(row.expires > deadline for row in previous.history)
        ):
            raise Denied
        if second is not None:
            _interval(second)
            self._second(second, earliest, self.until_at, self.ceiling, starts)
            if (
                self.previous != first
                or second.history != first.history
                or second.approval is None
            ):
                raise Denied
            approvals = [approval, second.approval]
            cuts = [cut for cut in earlier[1:] if cut is not None]
            cuts.append(previous)
            for n, cut in enumerate(cuts, 3):
                if cut is not previous:
                    _interval(cut)
                if (
                    cut.cycle != n
                    or cut.history != first.history
                    or not cut.stopped
                    or cut.withdrawn
                    or cut.supplement != self.supplement
                    or cut.ends != self.until_at
                    or not earliest < cut.deadline <= limit
                    or cut.approval is None
                ):
                    raise Denied
                approvals.append(cut.approval)
            self._pins(*approvals)
        elif previous.cycle == self.previous.cycle:
            if previous != self.previous:
                raise Denied
        else:
            # Both later cycles use this amendment. A second cycle that was
            # already closed at migration was checked under SC157 in check().
            self._second(previous, earliest, self.until_at, self.ceiling, starts)
        if cycle == 2:
            if previous_approval is not None:
                raise Denied
        elif previous_approval is None or previous_approval != previous.approval:
            raise Denied
        else:
            _distinct(previous_approval, approval)

        (http, size), recovery = self.amendment.remainder()
        used_http, used_size = previous.reserved
        remaining = (
            http + first.reserved[0] - used_http,
            size + first.reserved[1] - used_size,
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
    ) -> Balance:
        """Compare the new immutable opening after the write and on restart."""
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
            or installed.stopped
            or installed.withdrawn
            or installed.ends != self.until_at
            or installed.deadline != deadline
            or installed.approval != approval
            or installed.supplement != self.supplement
            or installed.history != previous.history
        ):
            raise Denied
        return balance
