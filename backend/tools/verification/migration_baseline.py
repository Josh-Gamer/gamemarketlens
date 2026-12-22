"""Verify a reusable *predecessor* on the disconnected synthetic R6 fixture.

The trusted launcher owns provenance, container identity, construction from
the full reviewed Alembic chain, the artifact, and its independent review.
It supplies the historical scripts/dependencies digest through the predecessor
(separate from the new candidate's lifecycle script pin), verifies the image
and namespace, and measures the fixture receipts again on each instance.

Use capture on the original and a separate isolated restoration. bind creates
a proposal, never an approval. Before any subsequent restore use eligible with
separately trusted pins. Then choose against a fresh capture. Discard a drifted
instance and rebuild from scratch. This module never loads an artifact, runs a
command, opens a connection, or replaces rollback or migration_lifecycle.rehearse.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from types import ModuleType
from typing import Literal
from uuid import UUID

from sqlalchemy import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import CatalogLimits
from tools.database_plan import checksum, digest
from tools.verification import catalog_measurement as catalogs
from tools.verification import postgresql_foundation as pg
from tools.verification.product_queue_linux_boundary import PG_IMAGE

# Only public configuration settings enter the digest. Do not select entire
# server settings, connection strings, database contents or role credentials.
_PROFILE = """
SELECT current_setting('server_version_num')::int,
       current_setting('transaction_read_only')='on'
       AND current_setting('transaction_isolation')='repeatable read'
       AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
       AND NOT pg_is_in_recovery(),
       (extract(epoch FROM pg_postmaster_start_time())*1000000)::bigint,
       encode(sha256(convert_to(jsonb_build_array(
           current_setting('server_encoding'),d.datcollate,d.datctype,
           d.datlocprovider,d.datcollversion,current_setting('block_size'),
           current_setting('max_connections'),current_setting('shared_buffers'),
           current_setting('work_mem'),current_setting('jit'),
           current_setting('from_collapse_limit'),
           current_setting('join_collapse_limit'),
           current_setting('statement_timeout'),current_setting('lock_timeout'),
           current_setting('transaction_timeout'),current_setting('ssl'),
           current_setting('default_transaction_isolation')
       )::text,'UTF8')),'hex')
FROM pg_catalog.pg_database d WHERE d.datname=current_database()
"""


def _pins(*values: str) -> None:
    if not all(type(v) is str and checksum(v) for v in values):
        raise ValueError("Invalid baseline receipt.")


@dataclass(frozen=True, repr=False)
class Synthetic:
    """Independent, domain-separated pins from the guarded fixture.

    Bind the deployment profile, generator and seed, effective role grants,
    historical records, protected state and reconciled postings separately.
    Only synthetic, reproducible evidence belongs here.
    """

    configuration: str
    seed: str
    permissions: str
    history: str
    protected: str
    ledger: str

    def check(self) -> None:
        values = tuple(asdict(self).values())
        _pins(*values)
        if len(set(values)) != 6:
            raise ValueError("Incomplete synthetic evidence.")


@dataclass(frozen=True, repr=False)
class Capture:
    task: UUID
    instance: str
    boot: int
    server: int
    settings: str
    chain: str
    catalog: catalogs.Measurement
    fixture: Synthetic

    def verify(self, catalog: ModuleType) -> None:
        if (
            type(self.task) is not UUID
            or not self.task.int
            or type(self.boot) is not int
            or self.boot <= 0
            or type(self.server) is not int
            or not pg.is_supported_server_version(self.server)
            or type(self.catalog) is not catalogs.Measurement
            or type(self.fixture) is not Synthetic
            or type(self.catalog.full_bytes) is not int
            or type(self.catalog._dimensions) is not CatalogLimits
            or any(type(n) is not int for n in self.catalog._dimensions)
        ):
            raise ValueError("Incomplete isolated predecessor.")
        _pins(self.instance, self.settings, self.chain)
        self.fixture.check()
        self.catalog.verify(catalog)

    @property
    def key(self) -> str:
        return digest(
            [
                str(self.task),
                self.instance,
                self.boot,
                self.server,
                self.settings,
                self.chain,
                asdict(self.catalog),
                asdict(self.fixture),
            ]
        )


def capture(
    c: Connection,
    task: UUID,
    catalog: ModuleType,
    *,
    instance: str,
    chain: str,
    fixture: Synthetic,
) -> Capture:
    """Measure an already open, read-only local task migration transaction."""
    _pins(instance, chain)
    if type(fixture) is not Synthetic:
        raise ValueError("Missing synthetic receipts.")
    fixture.check()
    # Includes assertions, offline network guards, task ownership, loopback,
    # database, login, and server checks before any configuration measurement.
    catalogs._isolated(c, task)
    tx = c.get_transaction()
    server, safe, boot, settings = c.exec_driver_sql(_PROFILE).one()
    if tx is None or safe is not True:
        raise ValueError("Require a read-only isolated primary snapshot.")
    group = catalogs.measure(c, task, catalog)
    if c.get_transaction() is not tx or c.invalidated:
        raise ValueError("Interrupted baseline capture.")
    row = Capture(task, instance, boot, server, settings, chain, group, fixture)
    row.verify(catalog)
    return row


def _same(original: Capture, other: Capture, catalog: ModuleType) -> None:
    if type(original) is not Capture or type(other) is not Capture:
        raise ValueError("Missing independent instance.")
    original.verify(catalog)
    other.verify(catalog)
    if (
        original.instance == other.instance
        or original.boot == other.boot
        or original.chain != other.chain
        or original.server != other.server
        or original.settings != other.settings
        or original.catalog != other.catalog
        or original.fixture != other.fixture
    ):
        raise ValueError("Non-equivalent or shared baseline instance.")


@dataclass(frozen=True, repr=False)
class Baseline:
    original: Capture
    restored: Capture
    artifact: str
    full_chain_receipt: str
    image: str

    @property
    def key(self) -> str:
        return digest(
            [
                "synthetic-migration-baseline-v1",
                self.original.key,
                self.restored.key,
                self.artifact,
                self.full_chain_receipt,
                self.image,
            ]
        )


def bind(
    original: Capture,
    restored: Capture,
    catalog: ModuleType,
    *,
    artifact: str,
    chain: str,
    full_chain_receipt: str,
) -> Baseline:
    """Propose a manifest only after a full build and an equivalent restoration."""
    _pins(artifact, chain, full_chain_receipt)
    _same(original, restored, catalog)
    if chain != original.chain or len({artifact, chain, full_chain_receipt}) != 3:
        raise ValueError("Missing full chain or distinct artifact evidence.")
    return Baseline(original, restored, artifact, full_chain_receipt, PG_IMAGE)


@dataclass(frozen=True, repr=False)
class Pins:
    """From the trusted launcher, never from the candidate or artifact itself."""

    approved_manifest: str
    artifact: str
    chain: str
    full_chain_receipt: str
    configuration: str
    seed: str


def eligible(
    baseline: Baseline | None,
    catalog: ModuleType,
    pins: Pins | None,
    *,
    force_full: bool = False,
) -> bool:
    """Pre-restore metadata check only. Never takes a path or executes input."""
    if (
        force_full is not False
        or type(baseline) is not Baseline
        or type(pins) is not Pins
    ):
        return False
    try:
        _pins(pins.approved_manifest, pins.configuration, pins.seed)
        verified = bind(
            baseline.original,
            baseline.restored,
            catalog,
            artifact=pins.artifact,
            chain=pins.chain,
            full_chain_receipt=pins.full_chain_receipt,
        )
        return (
            baseline == verified
            and verified.key == pins.approved_manifest
            and verified.original.fixture.configuration == pins.configuration
            and verified.original.fixture.seed == pins.seed
        )
    except (TypeError, ValueError, AttributeError):
        return False


def choose(
    baseline: Baseline | None,
    current: Capture | None,
    catalog: ModuleType,
    pins: Pins | None,
    *,
    task: UUID,
    instance: str,
    force_full: bool = False,
) -> Literal["full_rebuild", "reuse_predecessor"]:
    """Require fresh parity in addition to pre-restore approval. No upgrade credit."""
    if (
        baseline is None
        or type(current) is not Capture
        or not eligible(baseline, catalog, pins, force_full=force_full)
        or current.task != task
        or current.instance != instance
        or current.instance == baseline.restored.instance
        or current.boot == baseline.restored.boot
    ):
        return "full_rebuild"
    try:
        _same(baseline.original, current, catalog)
    except (TypeError, ValueError, AttributeError):
        return "full_rebuild"
    return "reuse_predecessor"
