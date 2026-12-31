"""Verify a full admission-stop journal and restoration before a new claim.

Supported interruptions precede upgrade dispatch. The external, pinned
launcher checks platform identity, controls, access evidence and policy.
Each subsequent fixed slot requires proof of all earlier interruptions.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.database_diagnostics import Denied
from tools.database_followon_return import FollowOnReturn
from tools.database_panel_quiescence import PanelQuiescenceReturn
from tools.database_panel_return import PanelReturn
from tools.database_plan import Scope, checksum, digest
from tools.database_prewrite import Miss
from tools.database_reconciliation import Reconciliation, _read
from tools.database_succession_return import SuccessionReturn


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

    def verify(self, claim: Path, scope: Scope, *, release: bool = False) -> None:
        from game_market_intel.storage.postgresql import (
            cited_catalog as cited,
        )
        from game_market_intel.storage.postgresql import (
            continuation_catalog as continuation,
        )
        from game_market_intel.storage.postgresql import (
            disposition_catalog as disposition,
        )
        from game_market_intel.storage.postgresql import (
            intake_catalog as intake,
        )

        cited_pair = scope.revision == continuation.REVISION
        interrupted = cited_pair or scope.revision == intake.REVISION
        if cited_pair:
            if release or claim.suffix != ".upgrade":
                raise Denied
            old, new = continuation, cited
        else:
            old, new = (intake, continuation) if interrupted else (disposition, intake)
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
            closed = self._journal(
                claim.parent, scope.valid_from, interrupted, release or cited_pair
            )
            drain, read, restored = (
                json.loads(_read(claim.parent / f"{key}-{label}.json", pin))
                for key, label, pin in (
                    (self.previous, "drain", self.drain),
                    (
                        self.restoration if interrupted else self.previous,
                        "returned" if interrupted else "reconcile",
                        self.readback,
                    ),
                    (self.restoration, "final", self.final),
                )
            )
            times = [datetime.fromisoformat(x["end"]) for x in (drain, read, restored)]
            if not times[0] < times[1] < times[2] < scope.valid_from:
                raise Denied
            if interrupted and not times[0] <= closed < times[1]:
                raise Denied
            for state, online in ((drain, True), (read, interrupted), (restored, True)):
                peers = state.pop("peers")
                state.pop("end")
                if len(peers) != 2 or any(
                    p["changes"] != 0 or (p["peers"] > 0) != online or p["peers"] < 0
                    for p in peers
                ):
                    raise Denied
            if interrupted:
                _returned(drain, read, cited_pair=cited_pair)
            catalog = drain["catalog"]
            if (
                digest(drain) != digest(read)
                or catalog["revision"] != old.REVISION
                or catalog["contract"] != old.CONTRACT
                or catalog["full"] != old.FULL_SHA256
                or catalog["compact"] != old.COMPACT_SHA256
            ):
                raise Denied
            _restored(read, restored)
        except (
            ValueError,
            OSError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ):
            raise Denied from None

    def _journal(
        self, folder: Path, begin: datetime, interrupted: bool, release: bool
    ) -> datetime:
        raw = _read(folder / f"{self.previous}.audit.jsonl", self.journal)
        rows = [json.loads(line) for line in raw.splitlines()]
        # Require the whole nested sequence. A suffix cannot exclude a write.
        expected: tuple[tuple[str, str, str], ...] = (
            ("baseline", "Owner", "verified"),
            ("precheck", "Migration", "verified"),
            ("audit_read", "Owner", "verified"),
            ("controls", "Operator", "verified"),
            ("audit_read", "Owner", "verified"),
            ("pause", "Operator", "driver_ack"),
            ("drain", "Owner", "verified"),
            ("suspend", "Operator", "driver_ack" if interrupted else "unknown"),
            ("quiescent" if interrupted else "reconcile", "Owner", "denied"),
        )
        opened: tuple[int, ...] = (0, 2, 3, 6, 7, 10, 12, 14, 16)
        closed: tuple[int, ...] = (1, 5, 4, 9, 8, 11, 13, 15, 17)
        if release:
            if not interrupted:
                raise Denied
            expected += (("audit_read", "Owner", "denied"),)
            opened += (17,)
            closed = (*closed[:-1], 19, 18)
        times = [datetime.fromisoformat(r["utc"]) for r in rows]
        if (
            any(t.utcoffset() != timedelta(0) for t in times)
            or len(rows) != 2 * len(expected)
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
        return times[-1]


def _returned(drain: dict[str, Any], read: dict[str, Any], *, cited_pair: bool) -> None:
    """Before dispatch both images are online. Keep installed allowances pinned."""
    supplement = drain["supplement"]
    if (
        set(supplement)
        != {"profiles", "proof", "original", "prior", "normal_and_recovery_after"}
        or not all(checksum(supplement[k]) for k in ("proof", "original", "prior"))
        or type(supplement["profiles"]) is not int
    ):
        raise Denied
    limits = supplement["normal_and_recovery_after"]
    if cited_pair:
        # Installed in SC135. All three images must include the same proof,
        # normal allowance and separate recovery reserve, compared in full.
        if (
            supplement["profiles"] <= 0
            or not isinstance(limits, list)
            or len(limits) != 2
            or any(
                not isinstance(pair, list)
                or len(pair) != 2
                or any(type(n) is not int or n <= 0 for n in pair)
                for pair in limits
            )
        ):
            raise Denied
    else:
        if supplement["profiles"] != 0 or limits is not None:
            raise Denied
        drain.pop("supplement")
    if "meter" not in drain:
        raise Denied
    drain.update(meter=read["meter"])
    _scanner(drain, read)
    if digest(drain) != digest(read):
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
    _scanner(before, after)
    _compare_tables(
        before,
        after,
        {"research_cost_control", "product_queue_control", "product_job_events"},
    )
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


def _scanner(before: dict[str, Any], after: dict[str, Any]) -> None:
    schedule = before["schedule"]
    if schedule != after["schedule"]:
        next_scan = datetime.fromisoformat(after["schedule"])
        if next_scan <= datetime.fromisoformat(schedule):
            raise Denied
        _compare_tables(before, after, {"closed_web_fee_control"})
        before["schedule"] = after["schedule"]


def _compare_tables(
    before: dict[str, Any], after: dict[str, Any], changes: set[str]
) -> None:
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


@dataclass(frozen=True)
class ReleaseRecovery:
    """Two distinct, restored SC134 holds, both before upgrade issuance."""

    initial: SuspensionRecovery
    observed: SuspensionRecovery

    def verify(self, claim: Path, scope: Scope) -> None:
        from game_market_intel.storage.postgresql import intake_catalog as intake

        first, last = self.initial, self.observed
        if (
            type(first) is not SuspensionRecovery
            or type(last) is not SuspensionRecovery
            or scope.revision != intake.REVISION
            or claim.suffix != ".upgrade"
            or len({first.previous, first.restoration, last.previous, last.restoration})
            != 4
            or first.decision == last.decision
            or first.recovery == last.recovery
        ):
            raise Denied
        first.verify(claim, scope)
        last.verify(claim.with_suffix(".reconciled-upgrade"), scope, release=True)
        try:
            self._continuity(claim.parent)
        except (
            ValueError,
            OSError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ):
            raise Denied from None

    def _continuity(self, folder: Path) -> None:
        def final(proof: SuspensionRecovery) -> dict[str, Any]:
            data = _read(folder / f"{proof.restoration}-final.json", proof.final)
            return dict(json.loads(data))

        before, after = final(self.initial), final(self.observed)
        raw = _read(
            folder / f"{self.observed.previous}.audit.jsonl", self.observed.journal
        )
        earlier = _read(
            folder / f"{self.initial.previous}.audit.jsonl", self.initial.journal
        )
        tickets = {
            UUID(json.loads(line)["ticket"])
            for data in (earlier, raw)
            for line in data.splitlines()
        }
        start = json.loads(raw.splitlines()[0])["utc"]
        opened = datetime.fromisoformat(start)
        old = before["control"]["queue"]
        revised = dict(old, revision=old["revision"] + 2)
        if (
            len(tickets) != 19
            or datetime.fromisoformat(before["end"]) >= opened
            or after["event_history"] != before["tables"]["product_job_events"]
            or len({e["id"] for s in (before, after) for e in s["events"]}) != 4
            or after["control"]["queue"] != revised
            or before["ledger"]["queue"][:3] != [old["revision"], True, True]
        ):
            raise Denied
        # The two independently proved transitions account for two additional
        # events. No change to original product data or financial balances.
        before["control"]["queue"] = revised
        before["ledger"]["queue"][0] = revised["revision"]
        _scanner(before, after)
        for name in (
            "research_cost_control",
            "product_queue_control",
            "product_job_events",
        ):
            count, pin = before["tables"][name]
            total, changed = after["tables"][name]
            added = 2 if name == "product_job_events" else 0
            if (
                total != count + added
                or not checksum(pin)
                or not checksum(changed)
                or name != "research_cost_control"
                and pin == changed
            ):
                raise Denied
            before["tables"][name] = after["tables"][name]
        for item in (before, after):
            for k in ("events", "event_history", "peers", "meter", "end"):
                item.pop(k)
        if digest(before) != digest(after):
            raise Denied


@dataclass(frozen=True)
class ConnectRecovery:
    """A closed, unmodified target after a pre-dispatch connection failure."""

    prior: ReleaseRecovery
    attempts: tuple[Miss, ...]
    decision: str

    def after(self, claim: Path) -> Path:
        # One deterministic successor for a given consumed claim, irrespective
        # of reviewer, new plan or clock. Competing attempts share this slot.
        previous = self.attempts[-1].previous
        return claim.with_suffix(f".after-{previous}")

    def verify(self, claim: Path, scope: Scope) -> None:
        try:
            if (
                type(self.prior) is not ReleaseRecovery
                or type(self.attempts) is not tuple
                or not self.attempts
                or not checksum(self.decision)
                or self.decision
                in (self.prior.initial.decision, self.prior.observed.decision)
            ):
                raise Denied
            self.prior.verify(claim, scope)
            root = claim.parent
            returned = self.prior.observed
            before = json.loads(
                _read(root / f"{returned.restoration}-final.json", returned.final)
            )
            tokens = {
                UUID(json.loads(line)["ticket"])
                for proof in (self.prior.initial, returned)
                for line in _read(
                    root / f"{proof.previous}.audit.jsonl", proof.journal
                ).splitlines()
            }
            scopes = {
                scope.key,
                self.decision,
                self.prior.initial.previous,
                self.prior.initial.restoration,
                returned.previous,
                returned.restoration,
            }
            slot = claim.with_suffix(".release-upgrade")
            for attempt in self.attempts:
                if (
                    type(attempt) is not Miss
                    or attempt.previous in scopes
                    or slot.is_symlink()
                    or not slot.is_file()
                    or slot.read_bytes() != attempt.previous.encode("ascii")
                ):
                    raise Denied
                scopes.add(attempt.previous)
                before = attempt.verify(root, before, tokens, scope.valid_from)
                slot = claim.with_suffix(f".after-{attempt.previous}")
        except (
            ValueError,
            OSError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ):
            raise Denied from None


RecoveryEvidence = (
    Reconciliation
    | SuspensionRecovery
    | ReleaseRecovery
    | ConnectRecovery
    | PanelReturn
    | PanelQuiescenceReturn
    | FollowOnReturn
    | SuccessionReturn
)
