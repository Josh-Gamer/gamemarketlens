"""SC183. Install the disabled position-zero projection on the SC182 branch."""

from collections.abc import Sequence

from sqlalchemy import Connection, text

from alembic import op
from game_market_intel.storage.postgresql.position_zero_catalog import verify_upgrade
from game_market_intel.storage.postgresql.position_zero_upgrade import install

revision: str = "r6pz0214"
down_revision: str | Sequence[str] | None = "r6rt0213"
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
    key = "gmi_position_zero"
    if any(k.startswith("gmi_") and k != key for k in attributes):
        raise RuntimeError("Unexpected secondary authority.")
    if key in attributes:
        from tools.database_migration import PositionZeroUpgrade, PositionZeroWrite

        binding = attributes.pop(key)
        if (
            type(binding) is not PositionZeroWrite
            or type(binding.plan) is not PositionZeroUpgrade
            or binding.used
            or attributes.get("connection") is not connection
        ):
            raise RuntimeError("Missing position-zero installation authority.")
        binding.check(connection, binding.plan.before.revision)
        install(
            connection,
            witness=binding.plan.history,
            until=binding.until,
            binding=binding.plan.installation,
        )
        verify_upgrade(connection)
        binding.consume(connection)
    else:
        # Only the local verifier may rehearse the always-inactive package.
        from tools.verification.migration_rehearsal import _target
        from tools.verification.offline_isolation import attest_offline_cli_guards

        database, login = _target(connection.engine)
        identity = connection.exec_driver_sql(
            "SELECT current_database(),session_user,current_user"
        ).one()
        if tuple(identity) != (database, login, login):
            raise RuntimeError("Unconfirmed isolated migration.")
        attest_offline_cli_guards()
        install(connection)
        verify_upgrade(connection)
    connection.execute(
        text("SELECT pg_catalog.set_config('search_path', :path, true)"),
        {"path": scope[0]},
    )
    if _version_scope(connection) != scope:
        raise RuntimeError("Migration version scope changed.")


def downgrade() -> None:
    raise RuntimeError("Preserve pending and completed one-use receipts.")
