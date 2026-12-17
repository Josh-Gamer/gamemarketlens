"""Bindings for a reviewed, offline rehearsal. Never grants a migration."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from tools.database_diagnostics import Denied
from tools.database_plan import checksum, digest

# Pins cover both cold starts, not just SQL admission on the successor.
CHECKS = (
    "migration-and-parity",
    "auth-session-admin",
    "password-receiver-checker",
    "history-research-continuation",
    "experiment-boundary",
    "durable-queue-worker",
    "ready-cycle",
    "worker-and-pools-closed",
    "no-outbound-or-business",
)


@dataclass(frozen=True)
class Startup:
    """Public build and isolated boot facts. Excludes all synthetic logins."""

    commit: str
    scripts: str
    configuration: str
    server: int
    catalog: str
    ready: tuple[int, int, int]
    released: int
    checks: tuple[str, ...]


@dataclass(frozen=True)
class Lifecycle:
    """Bind reviewed build inputs and both isolated startup records.

    The trusted launcher verifies the rehearsal manifest, its source hashes and
    independent review before pinning the plan. No URL or credential goes here.
    """

    commit: str
    release: str
    scripts: str
    configuration: str
    server: int
    catalogs: tuple[str, str]
    receipts: tuple[Startup, Startup]
    checks: tuple[str, ...]  # Required by the approved profile.
    recovery: str

    @property
    def key(self) -> str:
        return digest(asdict(self))

    def verify(self, release: str, before: str, after: str, compatibility: str) -> None:
        identifiers = (
            self.release,
            self.scripts,
            self.configuration,
            *self.catalogs,
            self.recovery,
            *(digest(asdict(row)) for row in self.receipts if type(row) is Startup),
        )
        if (
            not re.fullmatch(r"[0-9a-f]{40}", self.commit)
            or len(set(self.commit)) < 2
            or self.release != release
            or self.catalogs != (before, after)
            or type(self.server) is not int
            or not 180000 <= self.server < 190000
            or type(self.receipts) is not tuple
            or len(self.receipts) != 2
            or len(set(identifiers)) != len(identifiers)
            or not all(map(checksum, identifiers))
            or self.key != compatibility
            or CHECKS != self.checks
            or any(
                type(row) is not Startup
                or row.commit != self.commit
                or row.scripts != self.scripts
                or row.configuration != self.configuration
                or row.server != self.server
                or row.catalog != catalog
                or row.checks != CHECKS
                or row.ready != (503, 204, 503)
                or row.released != 6
                for row, catalog in zip(self.receipts, self.catalogs, strict=True)
            )
        ):
            raise Denied
