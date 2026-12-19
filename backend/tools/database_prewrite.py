"""Verify a stopped attempt before issuing any fresh maintenance plan.

No database access, operational authority or replay here. The trusted launcher
pins the entire transport transcript, independent images and reviewed decision.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import astuple, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_plan import Scope, checksum, digest
from tools.database_reconciliation import _read

_STAGES = (
    (0, 1, "baseline", "Owner", "verified"),
    (2, 5, "precheck", "Migration", "verified"),
    (3, 4, "audit_read", "Owner", "verified"),
    (6, 9, "controls", "Operator", "verified"),
    (7, 8, "audit_read", "Owner", "verified"),
    (10, 11, "pause", "Operator", "unknown"),
    (12, 13, "reconcile", "Owner", "denied"),
)
_LOST = re.compile(
    r"outcome Operator wait=(?:15|20|25|30)s "
    r"(connection_lost|connection_timeout|tls_timeout|compute_wake) "
    r"SQLSTATE=- sql_started=False stage=connect cause=\1 "
    r"preflight=\d+ms dns=\d+ms connect=\d+ms"
)


@dataclass(frozen=True)
class Miss:
    previous: str
    journal: str
    transport: str
    controls: str
    reconcile: str
    comparison: str

    def verify(
        self,
        folder: Path,
        before: dict[str, Any],
        tickets: set[UUID],
        until: datetime,
    ) -> dict[str, Any]:
        from tools.database_suspension import _scanner

        pins = astuple(self)
        if len(set(pins)) != len(pins) or not all(map(checksum, pins)):
            raise Denied
        raw = _read(folder / f"{self.previous}.audit.jsonl", self.journal)
        rows = [json.loads(line) for line in raw.splitlines()]
        times = [datetime.fromisoformat(r["utc"]) for r in rows]
        if (
            len(rows) != 2 * len(_STAGES)
            or any(t.utcoffset() != timedelta(0) for t in times)
            or times != sorted(times)
            or not datetime.fromisoformat(before["end"]) < times[0] <= times[-1] < until
        ):
            raise Denied
        for i, j, action, role, result in _STAGES:
            ticket = UUID(rows[i]["ticket"])
            if ticket in tickets or not ticket.int:
                raise Denied
            tickets.add(ticket)
            for k, outcome in ((i, "issued"), (j, result)):
                if rows[k] != dict(
                    operation=action,
                    role=role,
                    scope=self.previous,
                    result=outcome,
                    ticket=ticket.hex,
                    utc=rows[k]["utc"],
                ):
                    raise Denied

        def image(name: str, pin: str) -> dict[str, Any]:
            return dict(json.loads(_read(folder / f"{self.previous}-{name}.json", pin)))

        self._transport(folder)
        prior = image("controls", self.controls)
        after = image("reconcile", self.reconcile)
        if (
            image("comparison", self.comparison)
            != dict(observed=digest(after), result="unknown", step="pause")
            or not times[7] <= datetime.fromisoformat(prior["end"]) <= times[8]
            or not times[12] <= datetime.fromisoformat(after["end"]) <= times[13]
        ):
            raise Denied
        previous = before.copy()
        previous.update(events=[], event_history=before["tables"]["product_job_events"])
        for current in (prior, after):
            supplement = current["supplement"]
            if (
                current["events"] != []
                or current["fee_enabled"] is not True
                or type(supplement["profiles"]) is not int
                or supplement["profiles"] != 0
                or supplement["normal_and_recovery_after"] is not None
                or any(
                    not checksum(supplement[k]) for k in ("original", "proof", "prior")
                )
                or len(current["peers"]) != 2
                or any(
                    type(p["peers"]) is not int
                    or p["peers"] <= 0
                    or any(
                        type(p[k]) is not int or p[k] != 0
                        for k in ("changes", "new_connections", "in_tx", "not_idle")
                    )
                    for p in current["peers"]
                )
            ):
                raise Denied
            previous.setdefault("supplement", supplement)
            # Volatile statistics, timestamps and idle peer counts only.
            for field in ("peers", "end", "meter"):
                if field not in previous:
                    raise Denied
                previous[field] = current[field]
            _scanner(previous, current)
            if digest(previous) != digest(current):
                raise Denied
            previous = current.copy()
        return after

    def _transport(self, folder: Path) -> None:
        data = _read(folder / f"{self.previous}-transport.log", self.transport)
        lines = data.decode("ascii").splitlines()
        # The archived transport has no structured event for a failed dial.
        # Require its complete ordered transcript, not a substring search.
        expected = (
            f"receipt {self.previous}-plan ",
            "inspect baseline ",
            "fresh closed Owner ",
            f"receipt {self.previous}-baseline ",
            "state baseline ",
            "verified baseline ",
            "inspect precheck ",
            "fresh closed Migration ",
            "fresh closed Owner ",
            f"receipt {self.previous}-precheck ",
            "state precheck ",
            "verified precheck ",
            "inspect controls ",
            "fresh closed Operator ",
            "fresh closed Owner ",
            f"receipt {self.previous}-controls {self.controls}",
            "state controls ",
            "runtime witnesses controls ",
            "verified controls ",
            "outcome Operator ",
            "inspect reconcile ",
            "fresh closed Owner wait=30s verified ",
            f"receipt {self.previous}-reconcile {self.reconcile}",
            "state reconcile ",
            f"receipt {self.previous}-comparison {self.comparison}",
            "independent observation only unknown no further actions",
            "end pause 0 ",
            "held Denied database_migration.py ",
            "exit=1 stderr-chars=0",
        )
        if (
            len(lines) != len(expected)
            or any(
                not line.startswith(prefix)
                for line, prefix in zip(lines, expected, strict=True)
            )
            or not _LOST.fullmatch(lines[expected.index("outcome Operator ")])
            or lines[-1] != expected[-1]
            or any("write once" in line or "HOSTING" in line for line in lines)
        ):
            raise Denied


async def renew(
    failed: Scope,
    count: int,
    verify: Callable[[], None],
    prepare: Callable[[datetime, datetime], Scope],
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    delay: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> Scope:
    """Recheck the closed no-send proof and live authority on both sides.

    Prepare only a new plan. The coordinator must run all prechecks again.
    This path cannot extend the original expiry or retry a database write.
    """
    if type(count) is not int or count < 1 or not failed.controlled_upgrade:
        raise Denied
    # Count follows the verified predecessor chain. Cap the delay, never
    # reset the deadline or discard evidence to make a retry fit.
    seconds = min(60, 5 * count)
    verify()
    start = clock()
    if not failed.valid_from <= start < failed.valid_until - timedelta(seconds=seconds):
        raise Denied
    await delay(seconds)
    verify()
    at = clock()
    if not start + timedelta(seconds=seconds) <= at < failed.valid_until:
        raise Denied
    fresh = prepare(at, failed.valid_until)
    if (
        type(fresh) is not Scope
        or not checksum(fresh.safety_receipt)
        or fresh.safety_receipt == failed.safety_receipt
        or fresh != replace(failed, valid_from=at, safety_receipt=fresh.safety_receipt)
    ):
        raise Denied
    return fresh
