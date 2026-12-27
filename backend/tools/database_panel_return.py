"""Evidence for a separately approved panel upgrade after an interrupted dial.

No retry classification or SQL here. The reviewed controller also authenticates
the source of the transcript, control receipts, restore journal and fresh
preflight. The existing single reconciled claim is shared across new plans.
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import InitVar, astuple, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_plan import UPGRADE_ROLES, Scope, checksum, digest
from tools.database_reconciliation import _read

if TYPE_CHECKING:
    from tools.database_migration import PanelBlocksUpgrade

_DIAL = re.compile(
    rb"outcome Migration wait=30s unknown SQLSTATE=- sql_started=False "
    rb"stage=connect cause=unknown preflight=\d+ms dns=\d+ms "
    rb"preflight=\d+ms connect=\d+ms"
)


def _utc(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.utcoffset() != timedelta(0):
        raise Denied
    return moment


def _journal(raw: bytes, prior: Scope) -> None:
    """Verify the complete nested sequence, retaining the unresolved event."""
    steps = (
        ("baseline", "verified"),
        ("precheck", "verified"),
        ("controls", "verified"),
        ("pause", "driver_ack"),
        ("drain", "verified"),
        ("suspend", "driver_ack"),
        ("quiescent", "verified"),
        ("upgrade", "unknown"),
        ("reconcile", "denied"),
    )
    rows = [json.loads(line) for line in raw.splitlines()]
    times = [_utc(row["utc"]) for row in rows]
    if (
        len(times) != 24
        or times != sorted(times)
        or not prior.valid_from <= times[0] <= times[-1] < prior.valid_until
    ):
        raise Denied
    tickets: set[UUID] = set()

    def check(step: str, role: str, outcome: str, issued: UUID | None = None) -> UUID:
        row = rows.pop(0)
        ticket = UUID(row["ticket"])
        if (
            not ticket.int
            or (ticket in tickets if issued is None else issued != ticket)
            or row
            != dict(
                ticket=ticket.hex,
                operation=step,
                scope=prior.key,
                utc=row["utc"],
                role=role,
                result=outcome,
            )
        ):
            raise Denied
        tickets.add(ticket)
        return ticket

    for step, result in steps:
        role = UPGRADE_ROLES[step]
        current = check(step, role, "issued")
        if step in {"precheck", "controls", "quiescent"}:
            audit = check("audit_read", "Owner", "issued")
            check("audit_read", "Owner", "verified", audit)
        check(step, role, result, current)


def _image(
    root: Path, key: str, name: str, pin: str, *, resumed: bool
) -> tuple[datetime, dict[str, Any]]:
    row = dict(json.loads(_read(root / f"{key}-{name}.json", pin)))
    samples = row.pop("peers")
    if len(samples) != 2:
        raise Denied
    for sample in samples:
        count = sample["peers"]
        if (
            type(count) is not int
            or (count < 1 if resumed else count != 0)
            or any(type(value) is not int for value in sample.values())
            or sample
            != dict(peers=count, in_tx=0, new_connections=0, not_idle=0, changes=0)
        ):
            raise Denied
    return _utc(row.pop("end")), row


@dataclass(frozen=True)
class PanelReturn:
    previous: str
    plan: str
    journal: str
    quiescent: str
    readback: str
    restoration: str
    attempt: str
    result: str
    final: str
    decision: str
    evidence: str
    recovery: str
    transport: str
    transcript: InitVar[bytes]

    def __post_init__(self, transcript: bytes) -> None:
        # No raw trace or response stored in the plan. A stage label alone
        # cannot establish the absence of a write.
        if (
            type(transcript) is not bytes
            or len(transcript) > 2_000_000
            or hashlib.sha256(transcript).hexdigest() != self.transport
        ):
            raise Denied
        lines = transcript.splitlines()
        failures = [r for r in lines if r.startswith(b"outcome Migration ")]
        if (
            len(failures) != 1
            or not _DIAL.fullmatch(failures[0])
            or transcript.count(b"write once ") != 1
            or transcript.count(b"write once pause ") != 1
            or b"independent observation only unknown no further actions" not in lines
        ):
            raise Denied

    def require_transfer(self, journal: Path | None, plan: PanelBlocksUpgrade) -> None:
        """Only the same closure, owner and ledger, with a distinct unused grant."""
        try:
            if journal is None or not all(map(checksum, (self.previous, self.plan))):
                raise Denied
            raw = _read(journal.parent / f"{self.previous}-plan.json", self.plan)
            old = json.loads(raw)["plan"]
            left = old["preview"]
            right = plan.preview
            if (
                plan.predecessor_seal != old["predecessor_seal"]
                or plan.closure_decision != old["closure_decision"]
                or str(right.owner) != left["owner"]
                or right.ledger != left["ledger"]
            ):
                raise Denied
            ids = ("study", "task")
            pins = ("history", "projection", "seal", "release")
            for keys in (ids, pins):
                values = {left[k] for k in keys}
                values.update(str(getattr(right, k)) for k in keys)
                if len(values) != 2 * len(keys):
                    raise Denied
        except (ValueError, OSError, KeyError, TypeError, RecursionError):
            raise Denied from None

    def verify(self, claim: Path, scope: Scope) -> None:
        """Match the existing reservation before claiming its only successor."""
        from game_market_intel.storage.postgresql import panel_blocks_catalog as new
        from game_market_intel.storage.postgresql import panel_inline_catalog as old

        try:
            pins = astuple(self)
            if (
                not scope.controlled_upgrade
                or scope.revision != old.REVISION
                or scope.successor != new.REVISION
                or not all(type(pin) is str and checksum(pin) for pin in pins)
                or len(set(pins)) != len(pins)
                or scope.key in pins
                or claim.is_symlink()
                or not claim.is_file()
                or claim.read_bytes() != self.previous.encode("ascii")
            ):
                raise Denied
            root = claim.parent
            plan = json.loads(_read(root / f"{self.previous}-plan.json", self.plan))
            body = plan["plan"]
            prior = replace(
                scope,
                valid_from=_utc(plan["from_utc"]),
                valid_until=_utc(plan["until"]),
                safety_receipt=digest(body),
            )
            if (
                plan["scope"] != self.previous
                or prior.key != self.previous
                or prior.safety_receipt == scope.safety_receipt
                or prior.valid_until - prior.valid_from != timedelta(hours=1)
            ):
                raise Denied
            for side, version in (("before", old), ("after", new)):
                image = body[side]
                if (
                    image["revision"] != version.REVISION
                    or image["contract"] != version.CONTRACT
                    or image["full"] != version.FULL_SHA256
                    or image["compact"] != version.COMPACT_SHA256
                ):
                    raise Denied
            _journal(_read(root / f"{self.previous}.audit.jsonl", self.journal), prior)
            self._states(root, prior, scope.valid_from, body)
        except (
            ValueError,
            OSError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
            RecursionError,
        ):
            raise Denied from None

    def _states(
        self, root: Path, prior: Scope, begin: datetime, plan: dict[str, Any]
    ) -> None:
        from game_market_intel.research_reports.quality_pair import (
            experiment_panel_risk,
        )
        from tools.database_suspension import _restored

        held = 4 * experiment_panel_risk.UNIT
        idle, before = _image(
            root, self.previous, "quiescent", self.quiescent, resumed=False
        )
        confirmed, after = _image(
            root, self.previous, "reconcile", self.readback, resumed=False
        )
        catalog = plan["before"]
        queue = before["control"]["queue"].copy()
        revision = queue.pop("revision")
        cost = before["control"]["cost"]
        if (
            digest(before) != digest(after)
            or any(
                before["catalog"][k] != catalog[k]
                for k in ("revision", "contract", "full", "compact")
            )
            or type(revision) is not int
            or revision <= 0
            or plan["paused_controls"] != digest([cost, queue])
            or type(cost["active_count"]) is not int
            or cost["active_count"] != 1
            or type(before["interruption"]["panel"]["evaluation_panel_isolations"][0])
            is not int
            or type(cost["held_units"]) is not int
            or cost["held_units"] != held
            or before["interruption"]["panel"]["evaluation_panel_isolations"][0] != 3
            or before["previews"]["new"] is not None
        ):
            raise Denied
        marker = json.loads(
            _read(root / f"{self.restoration}-attempt.json", self.attempt)
        )
        ack = _utc(marker["when"])
        if (
            marker["ack"] is not True
            or marker["state"] != "commit_acknowledged_readback_required"
            or not re.fullmatch("[1-9][0-9]{0,19}", marker["xid"])
        ):
            raise Denied
        checked, restored = _image(
            root, self.restoration, "result", self.result, resumed=True
        )
        repeated, final = _image(
            root, self.restoration, "final", self.final, resumed=True
        )
        # Enforce ordering within each clock, not across adjacent samples
        # from different clocks. The return journal is checked by the launcher.
        if (
            not prior.valid_from < idle < confirmed < checked < repeated
            or not prior.valid_from < ack < prior.valid_until
            or max(ack, repeated) >= begin
            or restored["events"] != final["events"]
            or not all(checksum(event["id"]) for event in restored["events"])
            or restored["ledger"] != final["ledger"]
        ):
            raise Denied
        for state in (restored, final):
            _restored(deepcopy(before), state)
