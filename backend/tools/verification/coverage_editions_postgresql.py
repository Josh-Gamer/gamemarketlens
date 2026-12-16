"""SC125 migration regression for the backend task-PG acceptance suite.

After a change to the revision, generated functions or catalog pins, the
migration maintainer calls verify(migration) from the authorized isolated
fixture in backend/. Pass its migration Engine for a fresh, quiescent SC124
database. Run with assertions enabled. The fixture owns setup and teardown.

The check compares both catalogs, upgrades, rolls back and rechecks SC124.
Committed readback and row conservation belong to the separate fixture.
Offline pytest checks the revision linkage without opening a database.
"""

from sqlalchemy.engine import Connection, Engine

from alembic import command
from game_market_intel.storage.postgresql import (
    coverage_editions_catalog as candidate,
)
from game_market_intel.storage.postgresql import (
    reading_recovery_catalog as prior,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.database_diagnostics import Stage, capture
from tools.verification import postgresql_foundation as pg
from tools.verification.commercial_catalog_equivalence import verify as verify_parity
from tools.verification.migration_rehearsal import rollback_only

# The offline revision test checks both endpoints against the Alembic script.
__all__ = ["candidate", "prior", "verify"]


def _check(connection: Connection, *, installed: bool) -> None:
    contract = candidate if installed else prior
    assert pg._current_revision(connection) == (contract.REVISION,)
    full = contract.snapshot(connection)
    compact = contract.snapshot(connection, compact=True)
    verify_parity(connection, full, compact)
    assert catalog_fingerprint(full) == contract.FULL_SHA256
    assert catalog_fingerprint(compact) == contract.COMPACT_SHA256
    contract.admit_catalog(connection)


def verify(migration: Engine) -> None:
    """Run the real revision, including its own admission, and roll it back."""
    with rollback_only(migration) as connection:
        with capture(Stage.BEFORE):
            _check(connection, installed=False)
        with capture(Stage.UPGRADE):
            command.upgrade(pg._alembic_config(connection), candidate.REVISION)
        with capture(Stage.AFTER):
            _check(connection, installed=True)
            assert connection.in_transaction()
    with capture(Stage.READBACK), migration.connect() as connection:
        _check(connection, installed=False)
