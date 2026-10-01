"""Add independent preparation-artwork claims without changing SC6 or reports."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql import preparation_visual_schema as schema
from game_market_intel.storage.postgresql.native_visual_catalog import (
    admit_native_visual_catalog,
)

revision: str = "r6pv0035"
down_revision: str | Sequence[str] | None = "r6nv0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_native_visual_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.DDL)
    table = "gmi.prepared_identity_visual_claims"
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {table} FROM PUBLIC")
    op.execute(f"GRANT SELECT,INSERT ON {table} TO gmi_auth_function_owner")
    op.execute(
        f"CREATE POLICY prepared_visual_functions ON {table} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(schema.COMMAND)
    op.execute(f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} TO gmi_authenticated_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve consumed artwork claims and existing research.")
