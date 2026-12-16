"""Exercise one approved migration on a quiescent SC125–SC132 task DB.

The migration maintainer uses the offline task-PG fixture with assertions
enabled. Only the fixture can commit and compare protected rows on a new
connection. These checks always roll back, even on success.
"""

from types import ModuleType

from sqlalchemy.engine import Connection, Engine

from alembic import command
from game_market_intel.storage.postgresql import coverage_editions_catalog as prior
from game_market_intel.storage.postgresql import disposition_catalog as disposition
from game_market_intel.storage.postgresql import evaluation_catalog as candidate
from game_market_intel.storage.postgresql import lookup_catalog as lookup
from game_market_intel.storage.postgresql import product_observation_catalog as product
from game_market_intel.storage.postgresql import provider_catalog as provider
from game_market_intel.storage.postgresql import search_catalog as search
from game_market_intel.storage.postgresql import source_checkpoint_catalog as recovery
from game_market_intel.storage.postgresql import standing_catalog as standing
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.commercial_catalog_equivalence import verify as verify_parity

__all__ = [
    "candidate",
    "disposition",
    "lookup",
    "prior",
    "product",
    "provider",
    "recovery",
    "search",
    "standing",
    "verify",
    "verify_checkpoints",
    "verify_disposition",
    "verify_lookup",
    "verify_product_observation",
    "verify_provider",
    "verify_search",
    "verify_standing",
]


def _check(connection: Connection, contract: ModuleType) -> None:
    assert pg._current_revision(connection) == (contract.REVISION,)
    full = contract.snapshot(connection)
    compact = contract.snapshot(connection, compact=True)
    verify_parity(connection, full, compact)
    assert catalog_fingerprint(full) == contract.FULL_SHA256
    assert catalog_fingerprint(compact) == contract.COMPACT_SHA256
    contract.admit_catalog(connection)


def verify(migration: Engine) -> None:
    _exercise(migration, prior, candidate)


def verify_checkpoints(migration: Engine) -> None:
    _exercise(migration, candidate, recovery)


def verify_lookup(migration: Engine) -> None:
    _exercise(migration, recovery, lookup)


def verify_provider(migration: Engine) -> None:
    _exercise(migration, lookup, provider)


def verify_search(migration: Engine) -> None:
    _exercise(migration, provider, search)


def verify_product_observation(migration: Engine) -> None:
    _exercise(migration, search, product)


def verify_standing(migration: Engine) -> None:
    _exercise(migration, product, standing)


def verify_disposition(migration: Engine) -> None:
    _exercise(migration, standing, disposition)


def _exercise(migration: Engine, before: ModuleType, after: ModuleType) -> None:
    if (before, after) not in (
        (prior, candidate),
        (candidate, recovery),
        (recovery, lookup),
        (lookup, provider),
        (provider, search),
        (search, product),
        (product, standing),
        (standing, disposition),
    ):
        raise ValueError("Unexpected revision pair.")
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
            _check(connection, before)
            command.upgrade(pg._alembic_config(connection), after.REVISION)
            _check(connection, after)
            transaction.rollback()
    with migration.connect() as connection:
        _check(connection, before)
