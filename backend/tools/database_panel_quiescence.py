"""Check a spent SC171 successor stopped before the upgrade was issued.

The reviewed launcher authenticates the transcript, platform, authority and
fresh preflight. This evidence neither issues a ticket nor retries a write.
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import InitVar, asdict, astuple, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from tools.database_diagnostics import Denied, Role
from tools.database_panel_return import PanelReturn, _utc
from tools.database_plan import Purpose, Scope, checksum, digest
from tools.database_reconciliation import _read

if TYPE_CHECKING:
    from tools.database_migration import PanelBlocksUpgrade

_INVALID = (
    ValueError,
    OSError,
    KeyError,
    TypeError,
    IndexError,
    AttributeError,
    OverflowError,
    RecursionError,
)


def _online(root: Path, name: str, pin: str) -> tuple[datetime, dict[str, Any]]:
    state = json.loads(_read(root / f"{name}.json", pin))
    peers = state.pop("peers")
    # The service is running both at drain and on return. These are not
    # quiescence proofs. The new plan must still establish zero clients.
    if len(peers) != 2 or any(
        type(p["peers"]) is not int
        or p["peers"] <= 0
        or type(p["changes"]) is not int
        or p["changes"] != 0
        for p in peers
    ):
        raise Denied
    return _utc(state.pop("end")), state


def _fees(state: dict[str, Any]) -> str:
    from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
        UNIT,
    )

    cost = state["control"]["cost"]
    ledger = state["ledger"]
    site, owner, days = ledger["site"], ledger["by_owner"], ledger["by_day"]
    held = 4 * UNIT
    if (
        type(cost["held_units"]) is not int
        or cost["held_units"] != held
        or type(cost["active_count"]) is not int
        or cost["active_count"] != 1
        or owner[1:] != site[:-1]
        or site[2] != str(held)
        or days[3] != str(held)
        or type(site[3]) is not int
        or site[3] != 1
        or state["checks"]["busy_days"] != 2
    ):
        raise Denied
    return digest({**ledger, "queue": ledger["queue"][3:], "site": site[:-1]})


@dataclass(frozen=True)
class PanelQuiescenceReturn:
    prior: PanelReturn
    previous: str
    plan: str
    journal: str
    drain: str
    restoration: str
    readback: str
    attempt: str
    result: str
    final: str
    restore_start: str
    restore_journal: str
    restore_permit: str
    decision: str
    evidence: str
    recovery: str
    transport: str
    transcript: InitVar[bytes]

    def __post_init__(self, transcript: bytes) -> None:
        if (
            type(transcript) is not bytes
            or len(transcript) > 2_000_000
            or hashlib.sha256(transcript).hexdigest() != self.transport
        ):
            raise Denied
        # The six completed reads surround one acknowledged pause. Require
        # the entire ordered trace, including the failed nested owner audit.
        closed = (
            rb"read boundary \('callback', 'verified_closed', 'attempts', "
            rb"([1-9][0-9]*), 'returned', \1, 'rollback', 'idle_confirmed', "
            rb"'observations', 'cursor_only_not_delivery_proof'\)"
        )
        verified = (
            rb" wait=30s verified SQLSTATE=- stage_sql_hint=True "
            rb"stage=rollback cause=verified .*"
        )
        expected: list[bytes] = []
        for role in (b"Owner", b"Migration", b"Owner", b"Operator", b"Owner"):
            expected.extend((closed, b"fresh closed " + role + verified))
        expected.extend(
            (
                rb"enter_write_fence \('pause', .*",
                rb"write status \('Operator', 'commit_acknowledged_readback_required', "
                rb"'commit_acknowledged_readback_required Operator wait=30s driver_ack "
                rb"SQLSTATE=- stage_sql_hint=True stage=commit cause=driver_ack .*",
                closed,
                b"fresh closed Owner" + verified,
                rb"pre_return_failure \('Owner', 'connect', 'no_business_sql', "
                rb"'no_commit'.*",
                # Only this failed dial must have no observed or completed SQL.
                # Driver hints do not establish a cause or permission to retry.
                rb"dial evidence \('Owner', 'connect', 'remaining_us', [0-9]{1,20}, "
                rb"'last_completed', 'credential_access', 'observed_cursor_calls', "
                rb"0, '[^'\r\n]*'\)",
                rb"read boundary \('callback', 'not_entered', 'attempts', 0, "
                rb"'returned', 0, 'rollback', 'not_called'"
                rb"(?:, 'observations', 'cursor_only_not_delivery_proof')?\)",
                rb"failure boundary \('driver_sql', 'not_connected', 'identity', "
                rb"'not_entered', 'business', 'not_entered', 'commit', 'not_called', "
                rb"'driver_completed', 0\)",
                rb"outcome Owner wait=30s unknown SQLSTATE=- stage_sql_hint=False "
                rb"stage=connect cause=unknown(?: .*)?",
            )
        )
        prefixes = (
            b"read boundary ",
            b"fresh closed ",
            b"enter_write_fence ",
            b"write status ",
            b"pre_return_failure ",
            b"dial evidence ",
            b"failure boundary ",
            b"outcome ",
        )
        lines = [line for line in transcript.splitlines() if line.startswith(prefixes)]
        if (
            len(lines) != len(expected)
            or sum(transcript.count(p) for p in prefixes) != len(expected)
            or any(
                not re.fullmatch(pattern, line)
                for pattern, line in zip(expected, lines, strict=True)
            )
        ):
            raise Denied

    def after(self, claim: Path) -> Path:
        return claim.with_suffix(f".after-{self.previous}")

    def require_transfer(self, journal: Path | None, plan: PanelBlocksUpgrade) -> None:
        """All three previews have the same purpose and disjoint identities."""
        try:
            if (
                journal is None
                or type(self.prior) is not PanelReturn
                or not all(map(checksum, (self.previous, self.plan)))
            ):
                raise Denied
            self.prior.require_transfer(journal, plan)
            first, last = (
                json.loads(_read(journal.parent / f"{key}-plan.json", pin))
                for key, pin in (
                    (self.prior.previous, self.prior.plan),
                    (self.previous, self.plan),
                )
            )
            body = last["plan"]
            if (
                last["scope"] != self.previous
                or body["recovery"] != digest(asdict(self.prior))
                or body["predecessor_seal"] != plan.predecessor_seal
                or body["closure_decision"] != plan.closure_decision
                or body["preview"]["owner"] != str(plan.preview.owner)
                or body["preview"]["ledger"] != plan.preview.ledger
            ):
                raise Denied
            groups = (("study", "task"), ("history", "projection", "seal", "release"))
            for keys in groups:
                seen = {
                    row["plan"]["preview"][k] for row in (first, last) for k in keys
                }
                seen.update(str(getattr(plan.preview, k)) for k in keys)
                if len(seen) != 3 * len(keys):
                    raise Denied
        except _INVALID:
            raise Denied from None

    def verify(self, claim: Path, scope: Scope) -> None:
        try:
            if type(self.prior) is not PanelReturn or claim.suffix != ".upgrade":
                raise Denied
            pins = [
                v for k, v in vars(self).items() if k not in ("prior", "restore_start")
            ]
            slot = claim.with_suffix(".reconciled-upgrade")
            if (
                not all(type(p) is str and checksum(p) for p in pins)
                or len(set(pins)) != len(pins)
                or set(pins).intersection((*astuple(self.prior), scope.key))
                or slot.is_symlink()
                or not slot.is_file()
                or slot.read_bytes() != self.previous.encode("ascii")
            ):
                raise Denied
            root = claim.parent
            plan = json.loads(_read(root / f"{self.previous}-plan.json", self.plan))
            body = plan["plan"]
            interrupted = replace(
                scope,
                valid_from=_utc(plan["from_utc"]),
                valid_until=_utc(plan["until"]),
                safety_receipt=digest(body),
            )
            if (
                plan["scope"] != self.previous
                or interrupted.key != self.previous
                or interrupted.safety_receipt == scope.safety_receipt
                or interrupted.valid_until - interrupted.valid_from
                != timedelta(hours=1)
                or body["recovery"] != digest(asdict(self.prior))
            ):
                raise Denied
            self.prior.verify(claim, interrupted)
            old = json.loads(
                _read(root / f"{self.prior.previous}-plan.json", self.prior.plan)
            )
            if any(body[k] != old["plan"][k] for k in ("before", "after")):
                raise Denied
            times, tickets = self._journals(root, interrupted, scope.valid_from)
            self._states(root, plan, scope, times, tickets)
        except _INVALID:
            raise Denied from None

    def _journals(
        self, root: Path, interrupted: Scope, begin: datetime
    ) -> tuple[list[datetime], set[str]]:
        from tools.database_suspension import SuspensionRecovery

        proof = SuspensionRecovery(
            self.previous,
            self.journal,
            self.drain,
            self.readback,
            self.restoration,
            self.final,
            self.decision,
            self.recovery,
        )
        start = _utc(self.restore_start)
        end = start + timedelta(minutes=12)
        # Acknowledged suspend, nested audit refusal and outer refusal.
        # The full twenty-event sequence leaves no upgrade or retry ticket.
        closed = proof._journal(root, start, interrupted=True, release=True)
        if end > interrupted.valid_until or closed >= begin:
            raise Denied
        used: set[str] = set()
        for key, pin in (
            (self.prior.previous, self.prior.journal),
            (self.previous, self.journal),
        ):
            raw = _read(root / f"{key}.audit.jsonl", pin)
            for line in raw.splitlines():
                event = json.loads(line)
                if key == self.previous and _utc(event["utc"]) < interrupted.valid_from:
                    raise Denied
                if event["result"] == "issued":
                    ticket = event["ticket"]
                    uid = UUID(ticket)
                    if uid.hex != ticket or not uid.int or ticket in used:
                        raise Denied
                    used.add(ticket)
        read = replace(
            interrupted,
            valid_from=start,
            valid_until=end,
            purpose=Purpose.READ,
            roles=(Role.OWNER, Role.OPERATOR),
            safety_receipt=self.restoration,
        )
        raw = _read(root / f"{read.key}.audit.jsonl", self.restore_journal)
        rows = [json.loads(line) for line in raw.splitlines()]
        times = [_utc(row["utc"]) for row in rows]
        if (
            len(rows) != 10
            or sorted(set(times)) != times
            or not start <= times[0] < times[-1] < min(end, begin)
        ):
            raise Denied
        for i, row in enumerate(rows):
            ticket = row["ticket"]
            if i % 2:
                if ticket != rows[i - 1]["ticket"]:
                    raise Denied
            elif ticket in used or UUID(ticket).hex != ticket or not UUID(ticket).int:
                raise Denied
            used.add(ticket)
            if row != dict(
                scope=read.key,
                operation="readback",
                ticket=ticket,
                utc=row["utc"],
                role=read.roles[(i // 2) % 2],
                result=("issued", "verified")[i % 2],
            ):
                raise Denied
        return times, used

    def _states(
        self,
        root: Path,
        plan: dict[str, Any],
        scope: Scope,
        times: list[datetime],
        tickets: set[str],
    ) -> None:
        from tools.database_suspension import _restored, _scanner

        older, previous = _online(
            root, f"{self.prior.restoration}-final", self.prior.final
        )
        stopped, drain = _online(root, f"{self.previous}-drain", self.drain)
        returned, before = _online(root, f"{self.restoration}-returned", self.readback)
        checked, result = _online(root, f"{self.restoration}-result", self.result)
        repeated, final = _online(root, f"{self.restoration}-final", self.final)
        queue = previous["control"]["queue"]
        paused = dict(
            queue, revision=queue["revision"] + 1, accepting=False, claiming=False
        )
        cost = dict(previous["control"]["cost"], enabled=False)
        if (
            not older < stopped < returned < checked < repeated < scope.valid_from
            or drain["control"] != dict(queue=paused, cost=cost)
            or drain["ledger"]["queue"][:3] != [paused["revision"], False, False]
            or drain["event_history"] != previous["tables"]["product_job_events"]
            or drain["tables"]["product_job_events"][0] != drain["event_history"][0] + 1
            or not older < _utc(drain["events"][0]["date"]) <= stopped
            or len({e["id"] for s in (previous, result) for e in s["events"]}) != 4
            or drain["events"][0]["id"]
            != hashlib.sha256(
                plan["control_receipt_keys"][0].encode("ascii")
            ).hexdigest()
            or plan["plan"]["paused_controls"]
            != digest([cost, {k: v for k, v in paused.items() if k != "revision"}])
            or any(_fees(row) != scope.fee_receipt for row in (previous, drain, final))
            or any(
                previous[k] != drain[k]
                for k in (
                    "catalog grants acl roles studies history stopped provider lookup "
                    "interruption previews supplement"
                ).split()
            )
            or drain["previews"]["new"] is not None
            or drain["interruption"]["closed"] != plan["plan"]["closure_decision"]
        ):
            raise Denied
        drain["meter"] = before["meter"]
        _scanner(drain, before)
        if digest(drain) != digest(before):
            raise Denied
        permit_key = digest([self.previous, "single-return-to-328-settings"])
        permit = json.loads(_read(root / f"{permit_key}.json", self.restore_permit))
        ack = json.loads(_read(root / f"{self.restoration}-attempt.json", self.attempt))
        utc = _utc(ack["when"])
        event = result["events"][-1]
        deadline = _utc(permit["deadline"])
        event_pin = hashlib.sha256(permit["event"].encode("ascii")).hexdigest()
        if (
            permit["scope"] != self.restoration
            or permit["prior"] != self.previous
            or permit["read"] != self.readback
            or permit["old"] != digest(before["control"])
            or permit["desired"] != digest(result["control"])
            or UUID(permit["ticket"]).hex in tickets
            or UUID(permit["ticket"]).version != 4
            or UUID(permit["event"]).version != 4
            or event_pin != event["id"]
            or not returned <= _utc(event["date"]) <= checked
            or not times[3] < utc < times[4]
            or not utc < deadline < _utc(self.restore_start) + timedelta(minutes=12)
            or ack["ack"] is not True
            or ack["state"] != "commit_acknowledged_readback_required"
            or not re.fullmatch("[1-9][0-9]{0,19}", ack["xid"])
            or result["events"] != final["events"]
            or result["ledger"] != final["ledger"]
        ):
            raise Denied
        # Keep database and controller clocks separate.
        drift = timedelta(seconds=4)
        for stamp, index in ((returned, 0), (checked, 4), (repeated, 8)):
            if not times[index] - drift <= stamp <= times[index + 1] + drift:
                raise Denied
        for state in (result, final):
            _restored(deepcopy(before), state)
