"""Verify immutable records before a separately authorized SC129 recovery.

The reviewed launcher binds incident, authorization, repair, backup and
new deployment. This module neither grants access nor executes an upgrade.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from tools.database_diagnostics import Denied
from tools.database_plan import Scope, checksum, digest


class Persistence(StrEnum):
    UNCHANGED = "verified_preimage"
    APPLIED = "verified_postimage"
    UNKNOWN = "unresolved"


def compare(observed: str, before: str, after: str) -> Persistence:
    """Use complete, independently verified state pins, never a version alone."""
    if before != after and all(map(checksum, (observed, before, after))):
        if observed == before:
            return Persistence.UNCHANGED
        if observed == after:
            return Persistence.APPLIED
    return Persistence.UNKNOWN


def _read(path: Path, expected: str) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise Denied
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise Denied
    return data


@dataclass(frozen=True)
class Reconciliation:
    previous: str
    journal: str
    quiescent: str
    readback: str
    restoration: str
    final: str
    decision: str
    recovery: str

    def verify(self, claim: Path, scope: Scope) -> None:
        from game_market_intel.storage.postgresql import lookup_catalog as old

        pins = tuple(asdict(self).values())
        if (
            not scope.controlled_upgrade
            or scope.revision != old.REVISION
            or not all(map(checksum, pins))
            or len(set(pins)) != len(pins)
            or scope.key in pins
            or claim.is_symlink()
            or not claim.is_file()
            or claim.read_bytes() != self.previous.encode("ascii")
        ):
            raise Denied
        try:
            self._verify_records(claim.parent, scope.valid_from)
        except (ValueError, OSError, KeyError, TypeError, IndexError):
            raise Denied from None

    def _verify_records(self, folder: Path, begin: datetime) -> None:
        from game_market_intel.storage.postgresql import lookup_catalog as old

        journal = _read(folder / f"{self.previous}.audit.jsonl", self.journal)
        rows = [json.loads(line) for line in journal.splitlines()]
        # The prior adapter persisted the observation and then stopped.
        # The denied observation alone is never proof of rollback.
        if (
            not all(row["scope"] == self.previous for row in rows)
            or sum(row["operation"] == "upgrade" for row in rows) != 2
            or [(r["operation"], r["role"], r["result"]) for r in rows[-6:]]
            != [
                ("quiescent", "Owner", "issued"),
                ("quiescent", "Owner", "verified"),
                ("upgrade", "Migration", "issued"),
                ("upgrade", "Migration", "unknown"),
                ("reconcile", "Owner", "issued"),
                ("reconcile", "Owner", "denied"),
            ]
            or rows[-6]["ticket"] != rows[-5]["ticket"]
            or len({r["ticket"] for r in rows[-6:]}) != 3
            or rows[-4]["ticket"] != rows[-3]["ticket"]
            or rows[-2]["ticket"] != rows[-1]["ticket"]
        ):
            raise Denied
        # PostgreSQL records end with clock_timestamp(). The journal uses
        # the operator clock. Require causal order on each clock separately.
        times = [datetime.fromisoformat(r["utc"]) for r in rows[-6:]]
        if times != sorted(times) or not times[-1] < begin:
            raise Denied
        quiet, read, restored = (
            json.loads(_read(folder / f"{key}-{name}.json", pin))
            for key, name, pin in (
                (self.previous, "quiescent", self.quiescent),
                (self.previous, "reconcile", self.readback),
                (self.restoration, "final", self.final),
            )
        )
        closed = datetime.fromisoformat(quiet.pop("end"))
        seen = datetime.fromisoformat(read.pop("end"))
        final = datetime.fromisoformat(restored["end"])
        catalog = quiet["catalog"]
        control = quiet["control"]
        queue = control["queue"]
        if (
            not closed < seen < final < begin
            or digest(quiet) != digest(read)
            or catalog["revision"] != old.REVISION
            or catalog["contract"] != old.CONTRACT
            or catalog["full"] != old.FULL_SHA256
            or catalog["compact"] != old.COMPACT_SHA256
            or len(quiet["peers"]) != 2
            or any(peer["peers"] != 0 or peer["changes"] for peer in quiet["peers"])
            or queue["accepting"] is not False
            or queue["claiming"] is not False
            or control["cost"]["enabled"] is not False
            or restored["control"]["queue"]
            != dict(
                queue, accepting=True, claiming=True, revision=queue["revision"] + 1
            )
            or restored["control"]["cost"] != dict(control["cost"], enabled=True)
            or any(
                quiet[key] != restored[key]
                for key in (
                    "catalog",
                    "acl",
                    "roles",
                    "lookup",
                    "studies",
                    "stopped",
                    "data",
                    "history",
                    "grants",
                    "proof",
                    "checks",
                )
            )
        ):
            raise Denied
