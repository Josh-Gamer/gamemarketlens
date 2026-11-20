"""Short committed transactions for each provider inspection, intent and receipt."""

import json
from collections.abc import Callable
from datetime import datetime
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    ResponseLookup,
)
from game_market_intel.research_reports.exhausted_model_recovery import (
    CancelLookup,
    FollowupLease,
    FollowupResult,
    cancel_after_claim,
    inspect_followup,
)


class PostgresqlFollowupStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def claim(self) -> FollowupLease | None:
        with self.engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            connection.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            wire = connection.scalar(
                text("SELECT gmi.claim_model_followup(:lease)"), {"lease": uuid4()}
            )
        if wire is None:
            return None
        return FollowupLease.model_validate_json(json.dumps(wire))

    def record(
        self, lease: FollowupLease, result: FollowupResult, *, intent: bool = False
    ) -> bool:
        command = "claim_model_followup_cancel" if intent else "finish_model_followup"
        with self.engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
            connection.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            result_value = connection.scalar(
                text(f"SELECT gmi.{command}(:lease,CAST(:result AS jsonb))"),
                {"lease": lease.lease_id, "result": result.model_dump_json()},
            )
        if type(result_value) is not bool:
            raise ValueError("Model follow-up transaction outcome is unknown.")
        return result_value

    def process(
        self,
        lease: FollowupLease,
        get_lookup: Callable[[], ResponseLookup],
        clock: Callable[[], datetime],
    ) -> None:
        try:
            lookup = get_lookup()
        except Exception:
            result = FollowupResult(check=RecoveryCheck(result="transport_unavailable"))
        else:
            result = inspect_followup(lease, lookup, clock=clock)
            if isinstance(lookup, CancelLookup):
                # A lost transaction acknowledgement consumes the durable intent.
                # Only a confirmed commit can reach the provider.
                cancel_after_claim(
                    lease,
                    result,
                    lookup,
                    lambda job, observed: self.record(job, observed, intent=True),
                    clock=clock,
                )
        if not self.record(lease, result):
            raise RuntimeError("Model follow-up lease ended before persistence.")
