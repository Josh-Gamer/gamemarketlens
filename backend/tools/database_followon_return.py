"""Reconcile a single interrupted intake pause before the SC174 follow-on.

The reviewed launcher pins the decision, original transcript, both independent
control events and the fresh three-role audit. The coordinator also checks the
old claim and the exact stop/return journals before acquiring its fixed slot.
"""

from __future__ import annotations

import json
from dataclasses import astuple, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_panel_return import _utc
from tools.database_plan import Scope, checksum, digest
from tools.database_reconciliation import _read

_PAUSE = (
    ("Owner", "baseline", "verified", 0, 1),
    ("Migration", "precheck", "verified", 2, 5),
    ("Owner", "audit_read", "verified", 3, 4),
    ("Operator", "controls", "verified", 6, 9),
    ("Owner", "audit_read", "verified", 7, 8),
    ("Operator", "pause", "driver_ack", 10, 11),
    ("Owner", "drain", "denied", 12, 13),
)
_READ = ("Owner", "readback", "verified", 0, 1)
_RETURN = tuple(
    (role, "readback", "verified", 2 * i, 2 * i + 1)
    for i, role in enumerate(("Owner", "Operator", "Owner", "Operator", "Owner"))
)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise Denied
    return record


def _journal(
    root: Path,
    key: str,
    pin: str,
    steps: tuple[tuple[str, str, str, int, int], ...],
    used: set[str],
) -> list[datetime]:
    if not checksum(key) or not checksum(pin):
        raise Denied
    raw = _read(root / f"{key}.audit.jsonl", pin)
    rows = [json.loads(line, object_pairs_hook=_unique) for line in raw.splitlines()]
    times = [_utc(row["utc"]) for row in rows]
    if len(rows) != 2 * len(steps) or sorted(set(times)) != times:
        raise Denied
    for role, operation, result, i, j in steps:
        ticket = rows[i]["ticket"]
        if UUID(ticket).hex != ticket or UUID(ticket).version != 4 or ticket in used:
            raise Denied
        used.add(ticket)
        for index, outcome in ((i, "issued"), (j, result)):
            row = rows[index]
            if row != dict(
                scope=key,
                ticket=ticket,
                role=role,
                operation=operation,
                result=outcome,
                utc=row["utc"],
            ):
                raise Denied
    return times


@dataclass(frozen=True)
class FollowOnReturn:
    previous: str
    plan: str
    journal: str
    stop: str
    ready: str
    permit: str
    attempt: str
    confirmed: str
    final: str
    original_decision: str
    successor_decision: str
    history: str
    current_fee: str
    audit: str

    def verify(self, claim: Path, scope: Scope) -> None:
        from game_market_intel.storage.postgresql import standing_followon_catalog

        try:
            pins = astuple(self)
            if (
                not all(type(v) is str and checksum(v) for v in pins)
                or len(set(pins)) != len(pins)
                or not scope.controlled_upgrade
                or scope.successor != standing_followon_catalog.REVISION
                or scope.key in pins
                or scope.fee_receipt != self.current_fee
                or scope.valid_until - scope.valid_from != timedelta(hours=1)
                or claim.suffix != ".upgrade"
                or claim.is_symlink()
                or not claim.is_file()
                or claim.stat().st_size != 64
                or claim.read_bytes() != self.previous.encode("ascii")
            ):
                raise Denied
            self._verify(claim.parent, scope)
        except (
            ValueError,
            OSError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
            OverflowError,
            RecursionError,
        ):
            raise Denied from None

    def _verify(self, root: Path, scope: Scope) -> None:
        def read(name: str, pin: str) -> dict[str, Any]:
            raw = _read(root / f"{name}.json", pin)
            row = json.loads(raw, object_pairs_hook=_unique)
            if not isinstance(row, dict):
                raise Denied
            return row

        key = self.previous
        plan = read(f"{key}-plan", self.plan)
        previous = replace(
            scope,
            valid_from=_utc(plan["from_utc"]),
            valid_until=_utc(plan["until"]),
            safety_receipt=plan["plan_receipt"],
            fee_receipt=plan["fee"],
        )
        events = plan["control_receipt_keys"]
        completed = root / f"{key}-verified.json"
        if (
            key != previous.key
            or plan["scope"] != key
            or plan["decision"] != self.original_decision
            or plan["predecessor"] != scope.revision
            or plan["successor"] != scope.successor
            or not checksum(previous.safety_receipt)
            or not checksum(previous.fee_receipt)
            or previous.safety_receipt == scope.safety_receipt
            or previous.fee_receipt == scope.fee_receipt
            or previous.valid_until - previous.valid_from != timedelta(hours=1)
            or len(events) != 2
            or len({UUID(k) for k in events}) != 2
            or any(UUID(k).version != 4 or str(UUID(k)) != k for k in events)
            or completed.exists()
            or completed.is_symlink()
        ):
            raise Denied
        prefix = f"return-{key}"
        stopped = read(f"stopped-{key}", self.stop)
        ready = read(f"{prefix}-ready", self.ready)
        permit = read(prefix, self.permit)
        attempt = read(f"{prefix}-attempt", self.attempt)
        confirmed = read(f"{prefix}-confirmed", self.confirmed)
        final = read(f"{prefix}-final", self.final)
        held = stopped["result"]
        last = final["final"]
        used = {UUID(k).hex for k in events}
        pause = _journal(root, key, self.journal, _PAUSE, used)
        check = _journal(root, stopped["scope"], stopped["receipt"], (_READ,), used)
        back = _journal(root, final["scope"], final["journal"], _RETURN, used)
        ack = _utc(attempt["when"])
        if (
            len({key, scope.key, stopped["scope"], final["scope"]}) != 4
            or not previous.valid_from < pause[0] < pause[-1] < check[0]
            or not check[-1] < back[0] < back[-1] < previous.valid_until
            or not back[-1] < scope.valid_from
            or back[-1] - back[0] >= timedelta(minutes=12)
            or not back[3] < ack < back[4]
            or not ack < _utc(permit["end"]) <= previous.valid_until
            or stopped["old"] != key
            or stopped["prior"] != self.journal
            or ready["scope"] != final["scope"]
            or attempt["scope"] != final["scope"]
            or attempt["state"] != "commit_acknowledged_readback_required"
            or permit["action"] != "restore"
            or permit["role"] != "Operator"
            or permit["scope"] != key
            or permit["decision"] != self.original_decision
            or permit["event"] != digest(events[1])
            or permit["release"] != ready["release"]
            or not checksum(permit["release"])
            or UUID(permit["ticket"]).hex in used
            or UUID(permit["ticket"]).version != 4
            or permit["read"] != self.ready
            or permit["old"] != held["control"]
            or permit["new"] != confirmed["control"]
            or final["prior"] != self.permit
            or final["read"] != digest(confirmed)
        ):
            raise Denied
        before = ready["status"]
        pins = confirmed["event_pins"]
        if (
            held["catalog"] != scope.revision
            or held["fee"] != previous.fee_receipt
            or held["online"] is not True
            or held["upgrade_absent"] is not True
            or held["eligible"] is not False
            or type(held["revision"]) is not int
            or type(held["n"]) is not int
            or held["revision"] != 337
            or held["n"] != 1
            or held["event_pins"] != pins[:1]
            or len(pins) != 2
            or len(set(pins)) != 2
            or not all(map(checksum, (*pins, held["book"], held["preserved"])))
            or not checksum(held["control"])
            or not checksum(confirmed["control"])
            or held["control"] == confirmed["control"]
            or digest(before) != digest(dict(held, end=before["end"]))
            or digest(confirmed)
            != digest(
                dict(
                    held,
                    end=confirmed["end"],
                    n=2,
                    revision=338,
                    event_pins=pins,
                    control=confirmed["control"],
                )
            )
            or digest(last) != digest(dict(confirmed, end=last["end"]))
        ):
            raise Denied
        # Compare like clocks. The reviewed controller verifies event payloads.
        stamps = [_utc(row["end"]) for row in (held, before, confirmed, last)]
        if stamps != sorted(set(stamps)) or stamps[-1] >= scope.valid_from:
            raise Denied
        drift = timedelta(seconds=4)
        cuts = (check, back[:2], back[4:6], back[-2:])
        for moment, (opened, closed) in zip(stamps, cuts, strict=True):
            if not opened - drift <= moment <= closed + drift:
                raise Denied
