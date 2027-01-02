"""Budget a standing read without minting a ticket or extending a deadline."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Literal

from game_market_intel.api.bff_standing_lanes import WRITE_MARGIN as WRITE_MARGIN
from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES
from tools.database_plan import Purpose

READ_TICKET = timedelta(seconds=180)
_FIRST_OPERATOR = timedelta(seconds=240)
OPERATOR_TRANSACTION = 70
PROTECTION = 12
# Arrival planning is independent of deployment observation freshness.
# Allow a full Operator cut including rollback after arrival.
ARRIVAL = 30
Cut = Literal["ticket", "transaction", "task", "lease", "authority"]


def first_ticket(cycle: int) -> timedelta:
    """Only the two opening Operator permits span READY and both GETs."""
    if type(cycle) is not int:
        raise ValueError("invalid_cycle")
    if cycle in CONTINUATION_CYCLES[1:]:
        return _FIRST_OPERATOR
    return READ_TICKET


def _until(start: datetime, bound: datetime, duration: timedelta) -> datetime:
    if start.tzinfo is not UTC or bound.tzinfo is not UTC or start >= bound:
        raise ValueError("Invalid standing read window.")
    return min(start + duration, bound)


def first_until(cycle: int, start: datetime, bound: datetime) -> datetime:
    return _until(start, bound, first_ticket(cycle))


def read_until(purpose: Purpose, start: datetime, bound: datetime) -> datetime:
    if purpose is not Purpose.READ:
        raise ValueError("Invalid standing read window.")
    return _until(start, bound, READ_TICKET)


@dataclass(frozen=True, slots=True)
class Headroom:
    """Signed values at one observation. An idle connection has no active cut."""

    ticket: float
    transaction: float | None
    task: float | None
    lease: float
    authority: float

    def tightest(self, *, ready: bool = False) -> tuple[Cut, float]:
        if ready and (self.transaction is not None or self.task is not None):
            raise ValueError("Unexpected open cut or task before readiness.")
        margins: list[tuple[Cut, float]] = []
        # The name is not yet submitted at READY. Its own deadline is
        # applied as soon as it is visible, never synthesized here.
        planned = ARRIVAL + OPERATOR_TRANSACTION - PROTECTION if ready else 0

        def add(kind: Cut, left: float, reserve: int) -> None:
            if type(left) not in (float, int) or not isfinite(left):
                raise ValueError("Missing standing clock.")
            margins.append((kind, left - reserve - planned))

        add("ticket", self.ticket, PROTECTION)
        if self.transaction is not None:
            add("transaction", self.transaction, PROTECTION)
        if self.task is not None:
            add("task", self.task, WRITE_MARGIN)
        add("lease", self.lease, WRITE_MARGIN)
        add("authority", self.authority, WRITE_MARGIN)
        return min(margins, key=lambda row: row[1])
