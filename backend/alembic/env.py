"""Alembic environment for the explicit PostgreSQL migration workflow."""

from __future__ import annotations

import os
from logging.config import fileConfig
from typing import cast

from pydantic import SecretStr
from sqlalchemy.engine import URL, Connection

from alembic import context
from game_market_intel.storage.postgresql import (
    POSTGRESQL_DRIVER,
    POSTGRESQL_METADATA,
    PostgresqlConfigurationError,
    create_postgresql_engine,
    parse_postgresql_url,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = POSTGRESQL_METADATA


def _configure_context(
    *, connection: Connection | None = None, url: URL | None = None
) -> None:
    common_options = {
        "target_metadata": target_metadata,
        "include_schemas": True,
        "version_table": "gmi_alembic_version",
        "version_table_schema": None,
        "transactional_ddl": True,
    }
    if connection is not None:
        context.configure(connection=connection, **common_options)
        return
    if url is None:
        raise PostgresqlConfigurationError("Alembic requires an explicit database URL.")
    context.configure(
        url=url,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **common_options,
    )


def run_migrations_offline() -> None:
    """Render PostgreSQL SQL with an inert URL and no connection attempt."""

    offline_url = URL.create(
        drivername=POSTGRESQL_DRIVER,
        username="offline",
        database="offline",
    )
    _configure_context(url=offline_url)
    with context.begin_transaction():
        context.run_migrations()


def _run_with_connection(connection: Connection) -> None:
    _configure_context(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Use a caller-owned connection or one explicit backend process setting."""

    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        _run_with_connection(cast(Connection, supplied_connection))
        return

    raw_database_url = os.environ.get("GMI_DATABASE_URL")
    if raw_database_url is None or not raw_database_url.strip():
        raise PostgresqlConfigurationError(
            "GMI_DATABASE_URL is required for online Alembic migration."
        )
    url = parse_postgresql_url(SecretStr(raw_database_url))
    engine = create_postgresql_engine(url)
    try:
        with engine.connect() as connection:
            _run_with_connection(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
