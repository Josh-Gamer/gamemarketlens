"""Independent readback of authenticated task submissions and product receipts.

A task identifies a parent for review. It cannot authorize an offer, replace an
Owner ledger check or prove that a companion source completed successfully.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Self
from uuid import UUID

from pydantic import Field, StrictInt, model_validator
from sqlalchemy import Connection, text

from game_market_intel.api.bff_standing_audit import Lane
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.storage.postgresql.standing_history import Unsettled

_READ = text(
    "SELECT gmi.provider_pending_task(:command,:scope,:decision,:approval,:ordinal)"
)


class Task(Frozen):
    parent: UUID = Field(repr=False)
    login: Hash = Field(repr=False)
    intent: Hash = Field(repr=False)
    lane: Lane
    ordinal: StrictInt = Field(ge=1, le=17)
    submitted: datetime
    deadline: datetime
    scope: Hash = Field(repr=False)
    approval: Hash = Field(repr=False)
    supplement: Hash = Field(repr=False)
    observation: Hash | None = Field(repr=False)
    received: datetime | None
    receipt: Hash | None = Field(repr=False)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        for at in (self.submitted, self.deadline):
            require_utc(at)
        if self.received is not None:
            require_utc(self.received)
        pins = (self.login, self.intent, self.scope, self.approval, self.supplement)
        if (
            not self.parent.int
            or self.submitted >= self.deadline
            or self.deadline > self.submitted + timedelta(minutes=10)
            or len(set(pins)) != len(pins)
            or "0" * 64 in (*pins, self.receipt, self.observation)
            or (self.receipt is None) != (self.received is None)
            or (self.observation is None) != (self.received is None)
            or self.received is not None
            and not self.submitted <= self.received < self.deadline
        ):
            raise ValueError("Inconsistent task receipt.")
        return self


def read(c: Connection, b: Installation, ordinal: int) -> Task | None:
    """An empty slot is not a completed job. A malformed read stops the lane."""
    try:
        b.check()
        if (
            b.intake is None
            or type(ordinal) is not int
            or not 1 <= ordinal <= b.window.turns
            or not c.in_transaction()
            or c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
        ):
            raise Unsettled()
        data = c.scalar(
            _READ,
            dict(
                command=b.registration,
                scope=b.window.permission,
                decision=b.window.authorization,
                approval=b.intake[0],
                ordinal=ordinal,
            ),
        )
        if data is None:
            return None
        if type(data) is dict:
            task = Task.model_validate_json(json.dumps(data, allow_nan=False))
            if (
                task.ordinal == ordinal
                and task.scope == b.window.permission
                and (task.approval, task.supplement) == b.intake
                and b.window.starts <= task.submitted
                and task.deadline <= b.window.ends
            ):
                return task
    except Exception:
        pass
    raise Unsettled()
