"""Review a consumed SC134 claim interrupted before any migration dispatch.

The trusted launcher separately verifies the platform, event IDs, access
receipts and data manifests. This check only admits the fixed second slot.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_plan import Scope, checksum, digest
from tools.database_reconciliation import Reconciliation, _read


@dataclass(frozen=True)
class SuspensionRecovery:
    previous: str
    journal: str
    drain: str
    readback: str
    restoration: str
    final: str
    decision: str
    recovery: str

    def verify(self, claim: Path, scope: Scope) -> None:
        from game_market_intel.storage.postgresql import (
            disposition_catalog as old,
        )
        from game_market_intel.storage.postgresql import (
            intake_catalog as new,
        )

        pins = tuple(asdict(self).values())
        try:
            if (
                not scope.controlled_upgrade
                or (scope.revision, scope.contract) != (old.REVISION, old.CONTRACT)
                or scope.successor != new.REVISION
                or not all(map(checksum, pins))
                or len(set(pins)) != len(pins)
                or scope.key in pins
                or claim.is_symlink()
                or not claim.is_file()
                or claim.read_bytes() != self.previous.encode("ascii")
            ):
                raise Denied
            self._journal(claim.parent, scope.valid_from)
            drain, read, restored = (
                json.loads(_read(claim.parent / f"{key}-{label}.json", pin))
                for key, label, pin in (
                    (self.previous, "drain", self.drain),
                    (self.previous, "reconcile", self.readback),
                    (self.restoration, "final", self.final),
                )
            )
            times = [datetime.fromisoformat(x["end"]) for x in (drain, read, restored)]
            if not times[0] < times[1] < times[2] < scope.valid_from:
                raise Denied
            for state, online in ((drain, True), (read, False), (restored, True)):
                peers = state.pop("peers")
                state.pop("end")
                if len(peers) != 2 or any(
                    p["changes"] != 0 or (p["peers"] > 0) != online or p["peers"] < 0
                    for p in peers
                ):
                    raise Denied
            catalog = read["catalog"]
            if (
                digest(drain) != digest(read)
                or catalog["revision"] != old.REVISION
                or catalog["contract"] != old.CONTRACT
                or catalog["full"] != old.FULL_SHA256
                or catalog["compact"] != old.COMPACT_SHA256
            ):
                raise Denied
            _restored(read, restored)
        except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError):
            raise Denied from None

    def _journal(self, folder: Path, begin: datetime) -> None:
        raw = _read(folder / f"{self.previous}.audit.jsonl", self.journal)
        rows = [json.loads(line) for line in raw.splitlines()]
        # Require the whole nested sequence. A suffix cannot exclude a write.
        expected = (
            ("baseline", "Owner", "verified"),
            ("precheck", "Migration", "verified"),
            ("audit_read", "Owner", "verified"),
            ("controls", "Operator", "verified"),
            ("audit_read", "Owner", "verified"),
            ("pause", "Operator", "driver_ack"),
            ("drain", "Owner", "verified"),
            ("suspend", "Operator", "unknown"),
            ("reconcile", "Owner", "denied"),
        )
        opened = (0, 2, 3, 6, 7, 10, 12, 14, 16)
        closed = (1, 5, 4, 9, 8, 11, 13, 15, 17)
        times = [datetime.fromisoformat(r["utc"]) for r in rows]
        if (
            len(rows) != 2 * len(expected)
            or times != sorted(times)
            or times[-1] >= begin
            or any(r["scope"] != self.previous for r in rows)
            or len({UUID(r["ticket"]) for r in rows}) != len(expected)
        ):
            raise Denied
        for i, j, (action, role, outcome) in zip(opened, closed, expected, strict=True):
            if rows[i]["ticket"] != rows[j]["ticket"]:
                raise Denied
            for row, result in ((rows[i], "issued"), (rows[j], outcome)):
                if (row["operation"], row["role"], row["result"]) != (
                    action,
                    role,
                    result,
                ):
                    raise Denied


def _restored(before: dict[str, Any], after: dict[str, Any]) -> None:
    # Compare whole images, normalizing only the two switches, queue event,
    # scanner clock and volatile statistics checked by the launcher's audit.
    q = before["control"]["queue"]
    cost = before["control"]["cost"]
    revision = q["revision"]
    resumed = dict(q, revision=revision + 1, accepting=True, claiming=True)
    if (
        q["accepting"] is not False
        or q["claiming"] is not False
        or cost["enabled"] is not False
        or before["fee_enabled"] is not True
        or before["ledger"]["queue"][:3] != [revision, False, False]
        or before["ledger"]["site"][-1] is not False
        or len(before["events"]) != 1
        or before["events"][0]["queue"] != q
        or len(after["events"]) != 2
        or after["events"][-1]["queue"] != resumed
        or after["events"][-1]["id"] == before["events"][0]["id"]
    ):
        raise Denied
    before["control"]["queue"] = resumed
    cost["enabled"] = True
    before["ledger"]["queue"][:3] = [revision + 1, True, True]
    before["ledger"]["site"][-1] = True
    after["events"].pop()
    schedule = before["schedule"]
    changes = {"research_cost_control", "product_queue_control", "product_job_events"}
    if after["schedule"] != schedule:
        next_scan = datetime.fromisoformat(after["schedule"])
        if next_scan <= datetime.fromisoformat(schedule):
            raise Denied
        changes.add("closed_web_fee_control")
        before["schedule"] = after["schedule"]
    for name in changes:
        count, pin = before["tables"][name]
        total, updated = after["tables"][name]
        event = name == "product_job_events"
        if (
            total != count + int(event)
            or (not event and count != 1)
            or pin == updated
            or not checksum(pin)
            or not checksum(updated)
        ):
            raise Denied
        before["tables"][name] = after["tables"][name]
    for state in (before, after):
        state.pop("meter")
        for key in (
            "acl roles grants data history checks proof studies lookup "
            "provider stopped event_history scanner_policy cycle"
        ).split():
            if key not in state:
                raise Denied
    if digest(before) != digest(after):
        raise Denied


RecoveryEvidence = Reconciliation | SuspensionRecovery
