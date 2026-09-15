"""Finite R3 operator actions shared by synthetic acceptance and private execution."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    R3_LIMIT,
    r3_cost_policy,
)

Action = Literal[
    "global_init",
    "owner_init",
    "owner_enable",
    "global_enable",
    "global_close",
    "owner_close",
]
ACTIONS = (
    "global_init",
    "owner_init",
    "owner_enable",
    "global_enable",
    "global_close",
    "owner_close",
)
CONFIGURE = (
    "SELECT gmi.configure_research_cost(CAST(:policy AS jsonb),:limit,1,"
    ":enabled,:owner,:limit,1,:eligible)"
)


class R3OperatorUnavailable(Exception):
    """No raw database message, SQL parameters or credential-bearing exception."""


class R3Operator:
    """Bound owner and policy; no arbitrary SQL, reset, retry or policy replacement."""

    def __init__(
        self,
        factory: Callable[[], Session],
        owner: UUID,
        record: Callable[[dict[str, Any]], None],
    ) -> None:
        if type(owner) is not UUID or owner.int == 0:
            raise R3OperatorUnavailable()
        self._factory, self._owner, self._record = factory, owner, record
        self._attempted: set[str] = set()
        self._committed: set[str] = set()

    def snapshot(self) -> dict[str, Any]:
        try:
            with self._factory() as session:
                counts = [
                    session.execute(
                        text("SELECT count(*) FROM gmi." + table)
                    ).scalar_one()
                    for table in (
                        "research_cost_control",
                        "research_cost_owners",
                        "research_cost_operations",
                    )
                ]
                control = (
                    session.execute(
                        text(
                            "SELECT policy,enabled,limit_units,max_active,spent_units,"
                            "held_units,active_count FROM gmi.research_cost_control"
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                owner = (
                    session.execute(
                        text(
                            "SELECT eligible,limit_units,max_active,spent_units,"
                            "held_units,active_count FROM gmi.research_cost_owners "
                            "WHERE owner_user_id=:owner"
                        ),
                        {"owner": self._owner},
                    )
                    .mappings()
                    .one_or_none()
                )
                unrelated = session.execute(
                    text(
                        "SELECT count(*) FROM gmi.research_cost_operations "
                        "WHERE owner_user_id<>:owner"
                    ),
                    {"owner": self._owner},
                ).scalar_one()
                if counts[0] > 1 or counts[1] > int(owner is not None) or unrelated:
                    raise R3OperatorUnavailable()
                global_row = dict(control) if control is not None else None
                owner_row = dict(owner) if owner is not None else None
                if global_row is not None:
                    if global_row.pop("policy") != r3_cost_policy().model_dump(
                        mode="json"
                    ):
                        raise R3OperatorUnavailable()
                    global_row["policy_version"] = r3_cost_policy().version
                for row in (global_row, owner_row):
                    if row is not None and (
                        row["limit_units"] != R3_LIMIT or row["max_active"] != 1
                    ):
                        raise R3OperatorUnavailable()
                return {"counts": counts, "global": global_row, "owner": owner_row}
        except Exception:
            raise R3OperatorUnavailable() from None

    def apply(self, action: Action) -> dict[str, Any]:
        if (
            action not in ACTIONS
            or action in self._attempted
            or len(self._attempted) >= 6
        ):
            raise R3OperatorUnavailable()
        before = self.snapshot()
        global_row, owner_row = before["global"], before["owner"]
        if action == "global_init":
            allowed = before["counts"] == [0, 0, 0] and not self._attempted
        elif action == "owner_init":
            allowed = (
                "global_init" in self._committed
                and before["counts"] == [1, 0, 0]
                and global_row["enabled"] is False
            )
        elif action == "owner_enable":
            allowed = (
                self._committed == {"global_init", "owner_init"}
                and global_row["enabled"] is False
                and owner_row["eligible"] is False
                and before["counts"] == [1, 1, 0]
            )
        elif action == "global_enable":
            allowed = (
                self._committed == {"global_init", "owner_init", "owner_enable"}
                and global_row["enabled"] is False
                and owner_row["eligible"] is True
                and before["counts"] == [1, 1, 0]
            )
        elif action == "global_close":
            allowed = global_row is not None and global_row["enabled"] is True
        else:
            allowed = (
                global_row is not None
                and global_row["enabled"] is False
                and owner_row is not None
                and owner_row["eligible"] is True
            )
        if not allowed:
            raise R3OperatorUnavailable()
        # Persist the attempt BEFORE entering SQL. Unknown results are never replayed.
        self._record({"action": action, "phase": "attempted"})
        self._attempted.add(action)
        try:
            with self._factory() as session:
                result = session.execute(
                    text(CONFIGURE),
                    {
                        "policy": r3_cost_policy().model_dump_json(),
                        "limit": R3_LIMIT,
                        "enabled": action == "global_enable",
                        "owner": self._owner if action.startswith("owner_") else None,
                        "eligible": action == "owner_enable",
                    },
                ).scalar_one()
                if result is not True:
                    raise R3OperatorUnavailable()
                session.commit()
                self._committed.add(action)
                self._record({"action": action, "phase": "committed"})
        except Exception:
            self._record({"action": action, "phase": "commit_or_result_unknown"})
            raise R3OperatorUnavailable() from None
        after = self.snapshot()
        row = after["owner"] if action.startswith("owner_") else after["global"]
        field = "eligible" if action.startswith("owner_") else "enabled"
        if row[field] is not action.endswith("_enable"):
            raise R3OperatorUnavailable()
        self._record({"action": action, "phase": "verified", "state": after})
        return after
