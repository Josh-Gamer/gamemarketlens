"""Operator readback of original and amended standing allowances.

No actor here can infer actual traffic from a
reservation, count an expired offer as a completed job or create a new grant.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt, model_validator
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.storage.postgresql.standing_observation import UNITS

type Lane = Literal["name", "profile", "identity", "prepared", "web", "pdf"]
# PostgreSQL integer representation only. A successor additionally needs its
# own protected authorization and a complete, independently verified history.
MAX_CYCLE = 2_147_483_647
_LIMIT = {lane: (normal, http, size) for lane, _, normal, _, http, size in UNITS}
_READ = text("SELECT gmi.provider_interval_receipt(:command,:scope,:decision)")
_ZERO = "0" * 64


class Unsettled(Exception):
    """Requires independent evidence. Never replay the last operation."""

    read_reason: Literal["rejected", "read", "unexpected"] = "rejected"

    @classmethod
    def failed_read(cls, error: Exception) -> Self:
        """Retain a local category without carrying the row or driver exception."""
        failure = cls()
        if isinstance(error, (OSError, SQLAlchemyError)):
            failure.read_reason = "read"
        elif not isinstance(error, (Unsettled, ValueError)):
            failure.read_reason = "unexpected"
        return failure


class Entry(Frozen):
    cycle: StrictInt = Field(ge=1, le=MAX_CYCLE)
    ordinal: StrictInt = Field(ge=1, le=17)
    observation: Hash
    lane: Lane
    repair: StrictBool
    expires: datetime
    claimed: StrictBool
    registered: StrictBool
    delivered: StrictBool | None = Field(default=None, exclude_if=lambda v: v is None)
    http: StrictInt
    bytes: StrictInt
    closed_stage: StrictBool
    igdb_reconciled: StrictBool
    search_settled: StrictBool | None
    search_failed: StrictBool | None
    wikidata_permits: StrictInt | None

    @model_validator(mode="after")
    def check(self) -> Self:
        require_utc(self.expires)
        _, http, size = _LIMIT[self.lane]
        flags = (self.search_settled, self.search_failed, self.wikidata_permits)
        if (
            self.observation == _ZERO
            or self.repair
            or self.delivered is not None
            and self.cycle == 1
            or self.delivered is True
            and not self.registered
            or (self.http, self.bytes) != ((http, size) if self.claimed else (0, 0))
            or self.registered
            and not self.claimed
            or (self.closed_stage or self.igdb_reconciled)
            and not self.registered
            or (self.lane != "name" or not self.claimed)
            and flags != (None, None, None)
            or self.claimed
            and self.lane == "name"
            and (
                self.search_settled is None
                or self.wikidata_permits is None
                or not 0 <= self.wikidata_permits <= 3
            )
        ):
            raise ValueError("Invalid standing charge.")
        return self

    @property
    def closed(self) -> bool:
        """Necessary settlement flags only. Also require the independent audit."""
        return (
            self.claimed
            and self.registered
            and self.delivered is not False
            and self.closed_stage
            and self.igdb_reconciled
            and (
                self.lane != "name"
                or self.search_settled is True
                and self.search_failed is False
            )
        )


class Interval(Frozen):
    """Supplemental ceilings require both reviewed pins from this interval."""

    approval: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    supplement: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    cycle: StrictInt = Field(ge=1, le=MAX_CYCLE)
    deadline: datetime
    ends: datetime
    withdrawn: StrictBool
    stopped: StrictBool
    history: tuple[Entry, ...] = Field(max_length=51)

    @model_validator(mode="after")
    def check(self) -> Self:
        require_utc(self.ends)
        require_utc(self.deadline)
        if self.deadline > self.ends or (
            (self.approval is not None or self.supplement is not None)
            and (
                self.cycle == 1
                or self.approval == self.supplement
                or self.approval in (None, _ZERO)
                or self.supplement in (None, _ZERO)
            )
        ):
            raise ValueError("Invalid interval or amendment.")
        if self.cycle >= 4:
            head, tail = self.history[:4], self.history[4:]
            order = ("name", "profile", "name", "profile")
            if (
                self.approval is None
                or not all(row.cycle == 1 and row.closed for row in head)
                or sorted(row.lane for row in head) != sorted(order)
                or not all(row.cycle == self.cycle for row in tail)
                or tuple(row.lane for row in tail) != order[: len(tail)]
            ):
                raise ValueError("Invalid final pair history.")
        seen: set[str] = set()
        cycle = 0
        ordinal = 0
        charged: dict[str, int] = {}
        for item in self.history:
            if item.cycle > cycle:
                cycle = item.cycle
                ordinal = 0
            ordinal += 1
            if (
                item.cycle != cycle
                or cycle > self.cycle
                or item.ordinal != ordinal
                or item.observation in seen
                or item.cycle == self.cycle
                and (item.delivered is None) != (self.approval is None)
                or item.expires > self.deadline
            ):
                raise ValueError("Invalid standing history.")
            seen.add(item.observation)
            if item.claimed:
                charged[item.lane] = charged.get(item.lane, 0) + 1
                amended = item.delivered is not None
                if charged[item.lane] > self.limit(item.lane, amended):
                    raise ValueError("Lane limit exceeded.")
        return self

    @staticmethod
    def limit(lane: Lane, amended: bool) -> int:
        extra = 2 if amended and lane == "profile" else 0
        base, _, _ = _LIMIT[lane]
        return base + extra

    @property
    def reserved(self) -> tuple[int, int]:
        return sum(i.http for i in self.history), sum(i.bytes for i in self.history)

    @property
    def commitment(self) -> str:
        return digest(self.model_dump(mode="json", warnings="error"))

    def next_slot(self, lane: Lane, at: datetime) -> int:
        """No automatic repair or substitution for an unclaimed live offer."""
        require_utc(at)
        if self.stopped or self.withdrawn or at >= self.deadline or lane not in _LIMIT:
            raise Unsettled()
        for entry in self.history:
            if not entry.claimed and entry.cycle < self.cycle and entry.expires <= at:
                # The database requires a stopped predecessor before enrolment.
                continue
            if not entry.closed:
                raise Unsettled()
        used = sum(i.claimed and i.lane == lane for i in self.history)
        slot = 1 + sum(i.cycle == self.cycle for i in self.history)
        if (
            used >= self.limit(lane, self.approval is not None)
            or self.cycle >= 4
            and (slot > 4 or lane != ("name" if slot % 2 else "profile"))
        ):
            raise Unsettled()
        return slot


def read_interval(
    conn: Connection, *, registration: UUID, scope: str, decision: str
) -> Interval:
    """Call inside an independently opened, authorized read-only transaction."""
    try:
        if (
            conn.in_transaction()
            and conn.exec_driver_sql("SHOW transaction_read_only").scalar_one() == "on"
            and type(registration) is UUID
            and registration.version == 4
            and scope != decision
            and all(
                type(x) is str
                and len(x) == 64
                and x != _ZERO
                and not set(x) - set("0123456789abcdef")
                for x in (scope, decision)
            )
        ):
            data = conn.scalar(
                _READ, dict(command=registration, scope=scope, decision=decision)
            )
            if type(data) is dict:
                return Interval.model_validate_json(json.dumps(data, allow_nan=False))
    except Exception as error:
        failure = Unsettled.failed_read(error)
    else:
        failure = Unsettled()
    raise failure
