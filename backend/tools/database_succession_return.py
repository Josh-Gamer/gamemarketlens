"""One reviewed SC187 successor after an aborted upgrade and restored intake.

The launcher pins the independent stop and hosting witnesses, decisions and
release. Recheck the original claim, journals and control chain both before
the first read and before claiming the only reconciled installation slot.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import astuple, dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_followon_return import _journal, _unique
from tools.database_panel_return import _utc
from tools.database_plan import Scope, checksum, digest
from tools.database_reconciliation import _read

_STOP = (
    ("Owner", "baseline", "verified", 0, 1),
    ("Migration", "precheck", "verified", 2, 5),
    ("Owner", "audit_read", "verified", 3, 4),
    ("Operator", "controls", "verified", 6, 9),
    ("Owner", "audit_read", "verified", 7, 8),
    ("Operator", "pause", "driver_ack", 10, 11),
    ("Owner", "drain", "verified", 12, 13),
    ("Operator", "suspend", "driver_ack", 14, 15),
    ("Owner", "quiescent", "verified", 16, 19),
    ("Owner", "audit_read", "verified", 17, 18),
    ("Migration", "upgrade", "unknown", 20, 21),
    ("Owner", "reconcile", "denied", 22, 23),
)


def _reads(*roles: str) -> tuple[tuple[str, str, str, int, int], ...]:
    return tuple(
        (role, "readback", "verified", 2 * i, 2 * i + 1) for i, role in enumerate(roles)
    )


@dataclass(frozen=True, repr=False)
class SuccessionReturn:
    previous: str
    plan: str
    journal: str
    aborted: str
    conservation: str
    ready: str
    permit: str
    attempt: str
    switches: str
    final: str
    original_decision: str
    successor_decision: str
    history: str
    current_fee: str
    preflight: str
    snapshot: str
    audit: str

    def verify(self, claim: Path, scope: Scope) -> None:
        from game_market_intel.storage.postgresql import standing_successions_catalog

        try:
            pins = astuple(self)
            if (
                not all(type(v) is str and checksum(v) for v in pins)
                or len(set(pins)) != len(pins)
                or not scope.controlled_upgrade
                or scope.successor != standing_successions_catalog.REVISION
                or scope.key in pins
                or scope.fee_receipt != self.current_fee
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
            data = _read(root / f"{name}.json", pin)
            row = json.loads(data, object_pairs_hook=_unique)
            if not isinstance(row, dict) or digest(row) != pin:
                raise Denied
            return row

        key = self.previous
        plan = read(f"{key}-plan", self.plan)
        original = replace(
            scope,
            valid_from=_utc(plan["from_utc"]),
            valid_until=_utc(plan["until"]),
            safety_receipt=plan["plan_receipt"],
            fee_receipt=plan["fee"],
        )
        ids = plan["control_receipt_keys"]
        used = {UUID(k).hex for k in ids}
        completed = root / f"{key}-verified.json"
        if (
            original.key != key
            or plan["scope"] != key
            or plan["decision"] != self.original_decision
            or plan["predecessor"] != scope.revision
            or plan["successor"] != scope.successor
            or plan["preflight"] == self.snapshot
            or any(
                not timedelta(0)
                < item.valid_until - item.valid_from
                <= timedelta(hours=1)
                for item in (scope, original)
            )
            or original.safety_receipt == scope.safety_receipt
            or original.fee_receipt == scope.fee_receipt
            or len(ids) != 2
            or len(used) != 2
            or any(UUID(k).version != 4 or str(UUID(k)) != k for k in ids)
            or completed.exists()
            or completed.is_symlink()
        ):
            raise Denied

        prefix = f"sc187-intake-only-{key}"
        abort = read(f"{key}-observation-reconcile", self.aborted)
        held = read(f"{prefix}-conservation", self.conservation)
        ready = read(f"{prefix}-ready", self.ready)
        permit = read(prefix, self.permit)
        attempt = read(f"{prefix}-attempt", self.attempt)
        switches = read(f"{prefix}-switches", self.switches)
        final = read(f"{prefix}-final", self.final)
        fresh = read(f"preflight-{self.preflight}", self.snapshot)

        ticket = UUID(permit["ticket"])
        if ticket.version != 4 or ticket.hex in used:
            raise Denied
        used.add(ticket.hex)
        past = _journal(root, key, self.journal, _STOP, used)
        offline = _journal(
            root, held["scope"], held["journal_pin"], _reads("Owner"), used
        )
        back = _journal(
            root,
            final["scope"],
            final["journal_pin"],
            _reads("Owner", "Operator", "Operator", "Owner", "Owner"),
            used,
        )
        new = _journal(
            root,
            self.preflight,
            self.audit,
            _reads("Owner", "Owner", "Migration", "Operator"),
            used,
        )
        scopes = {key, held["scope"], final["scope"], self.preflight, scope.key}
        ack = _utc(attempt["when"])
        if (
            len(scopes) != 5
            or not original.valid_from <= past[0] < past[-1] < offline[0]
            or not offline[-1] < back[0] < back[3] < ack < back[4]
            or not ack < _utc(permit["end"]) <= original.valid_until
            or not back[-1] <= _utc(final["closed"]) < original.valid_until
            or not _utc(final["closed"]) < new[0] < new[-1] < scope.valid_from
            or not _utc(final["end"]) < _utc(fresh["before"]) < _utc(fresh["after"])
            or abort["scope"] != key
            or abort["action"] != "upgrade"
            or abort["step"] != "reconcile"
            or abort["transaction"] != "aborted"
            or abort["disposition"] != "stop"
            or abort["corroboration"] != "abort_and_preimage"
            or held["previous"] != self.aborted
            or ready["previous"] != self.conservation
            or permit["parent"] != key
            or permit["read"] != self.ready
            or permit["decision"] != self.original_decision
            or permit["revision"] != scope.revision
            or permit["action"] != "restore"
            or permit["role"] != "Operator"
            or attempt["claim"] != self.permit
            or attempt["state"] != "commit_acknowledged_readback_required"
            or attempt["ticket_pin"] != digest(ticket.hex)
            or switches["attempt"] != self.attempt
            or switches["previous"] != self.ready
            or final["previous"] != self.switches
            or final["claim"] != self.permit
            or final["previous_audit"] != self.journal
            or any(
                row["scope"] != final["scope"]
                for row in (ready, permit, attempt, switches)
            )
        ):
            raise Denied

        # This is the queue event's original raw UUID encoding, not JSON.
        event_ids = [hashlib.sha256(v.encode("ascii")).hexdigest() for v in ids]
        before = abort["state"]
        last = final["state"]
        ledger = deepcopy(before["ledger"])
        control = deepcopy(before["control"])
        if (
            before["catalog"]["revision"] != scope.revision
            or before["catalog"]["contract"] != scope.contract
            or control["queue"]["accepting"] is not False
            or control["queue"]["claiming"] is not False
            or control["cost"]["enabled"] is not False
            or control["cost"]["active_count"] != 0
            or control["cost"]["held_units"] != 0
            or before["events"] != last["events"][:1]
            or [row["id"] for row in last["events"]] != event_ids
            or permit["event"] != event_ids[1]
            or permit["old"] != digest(control)
            or permit["new"] != digest(last["control"])
            or abort["fees"] != original.fee_receipt
            or abort["authority"] != original.safety_receipt
        ):
            raise Denied
        revision = control["queue"]["revision"]
        if type(revision) is not int or ledger["queue"][:3] != [revision, False, False]:
            raise Denied
        control["queue"].update(revision=revision + 1, accepting=True, claiming=True)
        control["cost"]["enabled"] = True
        ledger["site"][-1] = True
        ledger["queue"][:3] = [revision + 1, True, True]
        restored = dict(before, ledger=ledger, control=control, events=last["events"])
        names = ("conservation", "readiness", "switches", "final")
        cuts = (held, ready, switches, final)
        fixed = ("fees", "books", "history", "journal", "complete", "baseline")
        end = _utc(abort["end"])
        for i, (name, row) in enumerate(zip(names, cuts, strict=True)):
            if (
                row["step"] != name
                or not end < _utc(row["start"]) < _utc(row["end"])
                or digest(row["state"]) != digest(before if i < 2 else restored)
                or row["new_charge_nano"] != 0
                or any(row[k] != abort[k] for k in fixed)
            ):
                raise Denied
            end = _utc(row["end"])
        reads = (held, ready, final)
        if (
            len({r["connection_pin"] for r in reads}) != 3
            or len(set(final["readbacks"])) != 3
            or sorted(final["readbacks"]) != sorted(r["read_pin"] for r in reads)
            or fresh["read_only"] is not True
            or fresh["scope"] != self.preflight
            or fresh["tickets"] != self.audit
            or fresh["catalog"]["revision"] != scope.revision
            or fresh["catalog"]["contract"] != scope.contract
            or digest(fresh["history"]) != self.history
            or digest(fresh["operator"]) != digest(control)
            or digest(fresh["ledger"]) != digest(ledger)
            or fresh["assessed"] != final["unresolved_nano"]
            or fresh["held"] != 0
        ):
            raise Denied
