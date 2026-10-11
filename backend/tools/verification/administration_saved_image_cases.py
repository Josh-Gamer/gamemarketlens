"""Adopted saved-image capability compatibility in the SC25 successor.

Only synthetic task databases are used. Existing definitions must be verified,
never repaired or replaced to make a migration pass.
"""

from sqlalchemy import text

from game_market_intel.storage.postgresql import saved_image_read_catalog as images
from game_market_intel.storage.postgresql.administration_catalog import (
    REVISION,
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from tools.verification import postgresql_foundation as pg


def verify(migration):
    with migration.begin() as connection:
        images.install(connection)
    with migration.connect() as connection:
        expected = images.snapshot(connection)
    changes = (
        f"ALTER FUNCTION gmi.{images.SIGNATURE} SET search_path=public",
        f"GRANT EXECUTE ON FUNCTION gmi.{images.SIGNATURE} TO PUBLIC",
    )
    for change in changes:
        try:
            with migration.begin() as connection:
                connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                connection.execute(text(change))
                pg._run_alembic(connection, "upgrade", REVISION)
        except pg.FoundationVerificationError as error:
            current = error.__context__
            while current is not None and not isinstance(current, ValueError):
                current = current.__cause__ or current.__context__
            assert current is not None
            assert str(current) == "Saved image read catalog is incompatible."
        else:
            raise AssertionError("Changed adopted image capability was accepted.")
        with migration.connect() as connection:
            admit_session_idle60_catalog(connection)
            images.admit(connection)
            assert images.snapshot(connection) == expected
    with migration.connect() as connection:
        transaction = connection.begin()
        pg._run_alembic(connection, "upgrade", REVISION)
        admit_administration_catalog(connection)
        assert images.snapshot(connection) == expected
        transaction.rollback()
        admit_session_idle60_catalog(connection)
        assert images.snapshot(connection) == expected
    return len(changes)
