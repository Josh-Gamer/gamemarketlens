"""SC174. Advance the standing cutoff once without opening a new interval."""

from collections.abc import Sequence

from sqlalchemy import Connection, text

from alembic import op
from game_market_intel.storage.postgresql.standing_followon_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.standing_followon_upgrade import install

revision: str = "r6sf0205"
down_revision: str | Sequence[str] | None = "r6pa0204"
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
    key = "gmi_standing_followon"
    if any(k.startswith("gmi_") and k != key for k in attributes):
        raise RuntimeError("Unexpected secondary authority.")
    if key in attributes:
        from tools.database_migration import StandingFollowOnWrite

        binding = attributes.pop(key)
        if (
            type(binding) is not StandingFollowOnWrite
            or binding.used
            or attributes.get("connection") is not connection
        ):
            raise RuntimeError("Missing bound standing authority.")
        binding.check(connection, binding.plan.before.revision)
        install(
            connection,
            witness=binding.plan.history,
            until=binding.until,
            append=binding.append,
        )
        if not binding.used:
            raise RuntimeError("Missing standing record.")
    else:
        install(connection)
    verify_upgrade(connection)
    # Alembic updates its unqualified version table after this function returns.
    connection.execute(
        text("SELECT pg_catalog.set_config('search_path', :path, true)"),
        {"path": scope[0]},
    )
    if _version_scope(connection) != scope:
        raise RuntimeError("Migration version scope changed.")


def downgrade() -> None:
    raise RuntimeError("Preserve standing history and all previous liabilities.")
