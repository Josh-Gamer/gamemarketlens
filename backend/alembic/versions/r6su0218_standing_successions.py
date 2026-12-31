"""SC187. Bind paired intervals to independent successor approvals."""

from collections.abc import Sequence

from sqlalchemy import Connection, text

from alembic import op
from game_market_intel.storage.postgresql.standing_successions_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.standing_successions_upgrade import install

revision: str = "r6su0218"
down_revision: str | Sequence[str] | None = "r6tw0217"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _version_scope(connection: Connection) -> tuple[str, int]:
    path, visible, expected = connection.exec_driver_sql(
        "SELECT pg_catalog.current_setting('search_path'),"
        " pg_catalog.to_regclass('gmi_alembic_version')::oid,"
        " pg_catalog.to_regclass('public.gmi_alembic_version')::oid"
    ).one()
    if expected is None or visible != expected:
        raise RuntimeError("Unexpected migration version table.")
    return path, expected


def upgrade() -> None:
    connection = op.get_bind()
    scope = _version_scope(connection)
    config = op.get_context().config
    if config is None:
        raise RuntimeError("Missing maintenance configuration.")
    attributes = config.attributes
    key = "gmi_standing_successions"
    if any(k.startswith("gmi_") and k != key for k in attributes):
        raise RuntimeError("Unexpected secondary authority.")
    if key in attributes:
        from tools.database_migration import StandingSuccessionsWrite

        binding = attributes.pop(key)
        if (
            type(binding) is not StandingSuccessionsWrite
            or binding.used
            or attributes.get("connection") is not connection
        ):
            raise RuntimeError("Missing standing succession authority.")
        binding.check(connection, binding.plan.before.revision)
        install(connection, witness=binding.plan.history, until=binding.until)
        verify_upgrade(connection)
        binding.consume(connection)
    else:
        install(connection)
        verify_upgrade(connection)
    # Alembic must update the same version table when this function returns.
    connection.execute(
        text("SELECT pg_catalog.set_config('search_path', :path, true)"),
        {"path": scope[0]},
    )
    if _version_scope(connection) != scope:
        raise RuntimeError("Migration version scope changed.")


def downgrade() -> None:
    raise RuntimeError("Preserve standing history and the one-use projection.")
