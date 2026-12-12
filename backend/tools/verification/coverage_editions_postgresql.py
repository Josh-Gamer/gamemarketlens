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
from tools.verification import postgresql_foundation as pg
from tools.verification.commercial_catalog_equivalence import verify as verify_parity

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
    database = migration.url.database or ""
    login = "gmi_g16k_migration_" + database.removeprefix("gmi_g16w_")
    if (
        migration.url.host != "127.0.0.1"
        or not pg.is_task_database_name(database)
        or migration.url.username != login
    ):
        raise ValueError("A restricted local task migration login is required.")
    with migration.connect() as connection:
        with connection.begin() as transaction:
            identity = connection.exec_driver_sql(
                "SELECT current_database(), session_user, current_user"
            ).one()
            if tuple(identity) != (database, login, login):
                raise ValueError("Unexpected task database or role.")
            _check(connection, installed=False)
            command.upgrade(pg._alembic_config(connection), candidate.REVISION)
            _check(connection, installed=True)
            transaction.rollback()
    with migration.connect() as connection:
        _check(connection, installed=False)
