"""Short committed calls for one closed-report financial check."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from json import dumps
from time import monotonic
from typing import Literal, Self
from uuid import UUID, uuid4

from pydantic import model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.research_reports.web_log_identity import WebLogIdentity
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork, TurnAction
from game_market_intel.sources.itad_projection import Closed


class ClosedFeeClaim(Closed):
    read_id: UUID
    operation_id: UUID
    owner_id: UUID
    expires_at: datetime
    action: Literal["lookup", "post"]
    identity: WebLogIdentity | None

    @model_validator(mode="after")
    def bound(self) -> Self:
        if (
            (self.action == "lookup") != (self.identity is not None)
            or self.expires_at.utcoffset() is None
            or not all(
                key.int for key in (self.read_id, self.operation_id, self.owner_id)
            )
        ):
            raise ValueError("Invalid closed source fee claim.")
        return self


type FeeLookupOutcome = Literal[
    "matched", "missing", "page_incomplete", "unavailable", "source_busy"
]


class ClosedWebFeeStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @contextmanager
    def _transaction(self) -> Iterator[Connection]:
        with self._engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            connection.exec_driver_sql("SET LOCAL statement_timeout='5s'")
            yield connection

    def discover(self) -> int:
        with self._transaction() as connection:
            count = connection.scalar(text("SELECT gmi.discover_closed_web_fees()"))
            if type(count) is not int or not 0 <= count <= 32:
                raise ValueError("Closed fee discovery count unavailable.")
        return count

    def claim(self, account: str) -> ClosedFeeClaim | None:
        read = uuid4()
        with self._transaction() as connection:
            data = connection.scalar(
                text("SELECT gmi.claim_closed_web_fee(:r,:a)"),
                {"r": read, "a": account},
            )
            if data is None:
                return None
            claim = ClosedFeeClaim.model_validate_json(dumps(data))
            if claim.read_id != read:
                raise ValueError("Closed source fee claim differs.")
        return claim

    def turn(
        self, work: SourceWork, action: TurnAction | Literal["dispatch"]
    ) -> SourceTurnResult:
        work.validate()
        if work.purpose != "fee_read" or work.request != work.operation:
            raise ValueError("Financial source turn differs.")
        with self._transaction() as connection:
            result = connection.scalar(
                text("SELECT gmi.closed_web_fee_turn(:r,:a,:ms)"),
                {
                    "r": work.request,
                    "a": action,
                    "ms": max(0, int((work.deadline - monotonic()) * 1000)),
                },
            )
            if type(result) is not dict or type(result.get("outcome")) is not str:
                raise ValueError("Financial turn acknowledgement is unknown.")
        return SourceTurnResult(result["outcome"], result.get("remaining_ms"))

    def record(
        self,
        claim: ClosedFeeClaim,
        outcome: FeeLookupOutcome,
        proof: WebCreditVerification | None,
        verified_at: datetime | None,
    ) -> None:
        with self._transaction() as connection:
            connection.execute(
                text(
                    "SELECT gmi.record_closed_web_fee("
                    ":r,:outcome,CAST(:row AS jsonb),:digest,:at)"
                ),
                {
                    "r": claim.read_id,
                    "outcome": outcome,
                    "row": proof.receipt.model_dump_json()
                    if proof is not None
                    else None,
                    "digest": proof.log_response_sha256 if proof is not None else None,
                    "at": verified_at,
                },
            )

    def assess(self, claim: ClosedFeeClaim) -> None:
        with self._transaction() as connection:
            outcome = connection.scalar(
                text("SELECT gmi.assess_closed_web_fee(:r)"), {"r": claim.read_id}
            )
            if (
                not isinstance(outcome, dict)
                or outcome.get("operation_id") != str(claim.operation_id)
                or outcome.get("owner_user_id") != str(claim.owner_id)
                or "actual_units" not in outcome
                or outcome["actual_units"] is not None
                or type(outcome.get("assessed_units")) is not int
                or outcome["assessed_units"] <= 0
            ):
                raise ValueError("Automatic source fee posting is unconfirmed.")
