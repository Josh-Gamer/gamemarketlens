"""Measure one reviewable catalog group on the disconnected R6 task fixture.

After candidate.install(c), while Alembic still records the predecessor:
    receipt = measure(c, task, candidate_catalog, installing=True)
    print(receipt.literal())  # proposal only, never a baseline write

Use measure(c, task, candidate_catalog).verify(candidate_catalog) on independent
post-upgrade readback. Keep the migration's own verify_upgrade checks in place.
The caller owns the transaction and the isolated fixture. No connection is opened.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from types import ModuleType
from uuid import UUID

from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql import provider_catalog as provider
from game_market_intel.storage.postgresql.research_cost_catalog import (
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.security_contract import marker_profile
from tools.verification import postgresql_foundation as pg
from tools.verification.migration_rehearsal import _target
from tools.verification.offline_isolation import attest_offline_cli_guards
from tools.verification.product_queue_linux_boundary import namespace_suffix

_ORDER = ("tables", "columns", "indexes", "policies", "functions", "constraints")
# The isolated migration login can inspect pg_catalog but lacks USAGE on gmi.
# Resolve the zero-argument function by catalog identity, never by execution.
_MARKER = text(
    "SELECT (SELECT p.prosrc FROM pg_catalog.pg_proc p "
    "JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace "
    "WHERE n.nspname='gmi' AND p.proname='security_contract_version' "
    "AND p.pronargs=0 AND p.prokind='f')"
)


def _counts(raw: object, limits: CatalogLimits) -> CatalogLimits:
    if (
        type(raw) is not dict
        or raw.keys() != set(_ORDER)
        or any(
            type(raw[k]) is not int or not 0 <= raw[k] < maximum
            for k, maximum in limits._asdict().items()
        )
    ):
        raise ValueError("Invalid catalog dimensions.")
    return CatalogLimits(**raw)


def isolated_pins(catalog: ModuleType) -> tuple[str, str, int]:
    """Use only the inert profile in an offline installation or baseline."""
    from game_market_intel.storage.postgresql import (
        position_zero_catalog,
        standing_eleventh_catalog,
        standing_expired_catalog,
        standing_replacement_catalog,
        standing_successions_catalog,
        standing_tenth_catalog,
        standing_twelfth_catalog,
    )

    if catalog is position_zero_catalog:
        return position_zero_catalog.DISABLED
    if catalog is standing_tenth_catalog:
        return standing_tenth_catalog.DISABLED
    if catalog is standing_eleventh_catalog:
        return standing_eleventh_catalog.DISABLED
    if catalog is standing_twelfth_catalog:
        return standing_twelfth_catalog.DISABLED
    if catalog is standing_successions_catalog:
        return standing_successions_catalog.DISABLED
    if catalog is standing_expired_catalog:
        return standing_expired_catalog.DISABLED
    if catalog is standing_replacement_catalog:
        return standing_replacement_catalog.DISABLED
    return catalog.FULL_SHA256, catalog.COMPACT_SHA256, catalog.FULL_BYTES


@dataclass(frozen=True)
class Measurement:
    revision: str
    contract: str
    observed_revision: str
    full_sha256: str
    compact_sha256: str
    full_bytes: int
    _dimensions: CatalogLimits

    @property
    def counts(self) -> dict[str, int]:
        return self._dimensions._asdict()

    def verify(self, catalog: ModuleType) -> None:
        """Compare the whole group, including its version, without updating pins."""
        full, compact, size = isolated_pins(catalog)
        if (
            self.revision != catalog.REVISION
            or self.observed_revision != catalog.REVISION
            or self.contract != catalog.CONTRACT
            or self.full_sha256 != full
            or self.compact_sha256 != compact
            or type(size) is not int
            or self.full_bytes != size
            or self._dimensions != _counts(catalog.COUNTS, catalog.LIMITS)
        ):
            raise ValueError("Versioned catalog pins differ.")

    def literal(self) -> str:
        counts = self.counts
        rows = "".join(f'        "{key}": {counts[key]},\n' for key in _ORDER)
        return (
            f"# {self.revision} / {self.contract}\n"
            "FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (\n"
            f'    "{self.full_sha256}",\n'
            f'    "{self.compact_sha256}",\n'
            f"    {self.full_bytes:_},\n"
            "    {\n" + rows + "    },\n)\n"
        )


def _isolated(c: Connection, task: UUID) -> None:
    database, login = _target(c.engine)
    if (
        not isinstance(task, UUID)
        or not task.int
        or c.engine.url.drivername != "postgresql+psycopg"
        or c.engine.url.port not in (None, 5432)
        or not c.in_transaction()
        or c.invalidated
    ):
        raise ValueError("Require an active task migration transaction.")
    suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
    attest_offline_cli_guards()
    raw = c.connection.driver_connection
    if (
        raw is None
        or raw.autocommit is not False
        or database != "gmi_g16w_" + suffix
        or (raw.info.hostaddr, raw.info.port, raw.info.dbname, raw.info.user)
        != ("127.0.0.1", 5432, database, login)
    ):
        raise ValueError("Unexpected isolated task endpoint.")
    db, session, current, local, port, version = c.exec_driver_sql(
        "SELECT current_database(),session_user,current_user,"
        "inet_server_addr()='127.0.0.1'::inet,inet_server_port(),"
        "current_setting('server_version_num')::int"
    ).one()
    if (db, session, current, local, port) != (database, login, login, True, 5432) or (
        not pg.is_supported_server_version(version)
    ):
        raise ValueError("Unconfirmed isolated migration identity.")


def _expected(catalog: ModuleType, installing: bool) -> str:
    """Identify the exact revision and its verifier using the repository graph."""
    if (
        type(installing) is not bool
        or not isinstance(catalog, ModuleType)
        or sys.modules.get(catalog.__name__) is not catalog
        or not catalog.__name__.startswith("game_market_intel.storage.postgresql.")
        or not catalog.__name__.endswith("_catalog")
    ):
        raise ValueError("Expected an installed repository catalog.")
    graph = ScriptDirectory(str(pg.BACKEND_ROOT / "alembic"))
    script = graph.get_revision(catalog.REVISION)
    if (
        script is None
        or script.revision != catalog.REVISION
        or script.module.verify_upgrade is not catalog.verify_upgrade
        or not isinstance(script.down_revision, str)
    ):
        raise ValueError("Catalog has no exact migration binding.")
    return script.down_revision if installing else script.revision


def measure(
    connection: Connection, task: UUID, catalog: ModuleType, *, installing: bool = False
) -> Measurement:
    """Return only version metadata, digests, canonical byte size and counts."""
    _isolated(connection, task)
    expected = _expected(catalog, installing)
    tx = connection.get_transaction()

    def version() -> None:
        if (
            tx is None
            or connection.get_transaction() is not tx
            or pg._current_revision(connection) != (expected,)
            or marker_profile(connection.execute(_MARKER).scalar_one())
            != catalog.CONTRACT
        ):
            raise ValueError("Different migration or security marker.")

    version()
    compact = catalog.snapshot(connection, compact=True)
    counts = _counts(compact["catalog"]["counts"], catalog.LIMITS)
    functions, envelope = provider.definition_inventory(
        connection, catalog.FUNCTION_NAMES_SQL, catalog.RELATIONS_SQL
    )
    relations = envelope["relations"]
    if (
        not 0 < len(functions) < catalog.FUNCTION_LIMIT
        or not 0 < len(relations) < catalog.RELATION_LIMIT
        or not 0 < len(envelope["triggers"]) < catalog.TRIGGER_LIMIT
        or type(envelope["extra_types"]) is not bool
        or any(compact[key] != value for key, value in envelope.items())
    ):
        raise ValueError("Inconsistent or incomplete catalog inventory.")
    sql = "WITH raw(value) AS MATERIALIZED (" + catalog.CATALOG_SQL + ")"
    full, size, observed = connection.execute(
        text(sql + provider._CANONICAL),
        {
            "functions": list(functions),
            "tables": [name for name, kind in relations if kind != "i"],
            "rest": json.dumps(envelope, sort_keys=True, separators=(",", ":"))[1:],
        },
    ).one()
    if (
        _counts(observed, catalog.LIMITS) != counts
        or not isinstance(full, str)
        or not re.fullmatch("[0-9a-f]{64}", full)
        or type(size) is not int
        or size <= 0
    ):
        raise ValueError("Invalid canonical catalog measurement.")
    version()
    return Measurement(
        catalog.REVISION,
        catalog.CONTRACT,
        expected,
        full,
        catalog_fingerprint(compact),
        size,
        counts,
    )
