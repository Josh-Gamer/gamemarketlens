"""Bounded metadata admission for one separately owned administration pool."""

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.storage.postgresql.administration_principal import (
    admit_administration_principal,
)
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    admit_administration_version,
)


def admit_administration_database(engine: Engine) -> str:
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
            profile = admit_administration_version(connection)
            admit_administration_principal(connection, profile=profile)
            return profile
    except Exception:
        raise ValueError("Administration database admission failed.") from None
