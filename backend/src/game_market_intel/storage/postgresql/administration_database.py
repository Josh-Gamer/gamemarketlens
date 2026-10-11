"""Bounded metadata admission for one separately owned administration pool."""

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.storage.postgresql.administration_catalog import (
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import (
    admit_administration_principal,
)


def admit_administration_database(engine: Engine) -> None:
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout='5s'"))
            connection.execute(text("SET LOCAL lock_timeout='3s'"))
            identity = connection.execute(
                text("SELECT current_database(),session_user")
            ).one()
            if tuple(identity) != (engine.url.database, engine.url.username):
                raise ValueError
            admit_administration_catalog(connection)
            admit_administration_principal(connection)
    except Exception:
        raise ValueError("Administration database admission failed.") from None
