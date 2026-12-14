"""Run verify(migration) against a quiescent SC125 task database.

The migration maintainer uses the offline task-PG fixture with assertions
enabled. Only the fixture can commit and compare protected rows on a new
connection. This check always rolls back, even on success.
"""

from sqlalchemy.engine import Connection, Engine

from alembic import command
from game_market_intel.storage.postgresql import coverage_editions_catalog as prior
from game_market_intel.storage.postgresql import evaluation_catalog as candidate
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.commercial_catalog_equivalence import verify as verify_parity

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
    if not __debug__:
        raise RuntimeError("Assertions are required.")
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
