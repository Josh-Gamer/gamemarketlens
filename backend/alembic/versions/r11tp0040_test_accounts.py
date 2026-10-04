"""Add eight designated test-account policy slots; grant no membership."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.test_account_schema import (
    CONFIGURE,
    DDL,
    MEMBER,
    READ,
    TABLES,
)

revision: str = "r11tp0040"
down_revision: str | Sequence[str] | None = "r10jr0039"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    admit_joint_recovery_catalog(op.get_bind())
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    # Fixed identity/slot columns cannot be moved by the function owner.
    op.execute(
        "GRANT UPDATE(enabled,updated_at) ON gmi.designated_test_accounts "
        "TO gmi_auth_function_owner"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (MEMBER, READ, CONFIGURE):
        op.execute(statement)
    for signature in (
        "designated_test_account(uuid)",
        "read_public_product_policy(uuid)",
        "configure_test_account(text,integer,uuid,uuid,text,text)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.read_public_product_policy(uuid) "
        "TO gmi_authenticated_runtime"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION "
        "gmi.configure_test_account(text,integer,uuid,uuid,text,text) "
        "TO gmi_operator_runtime"
    )
    # Existing auth/source/cost bodies and their SC10 fingerprint stay unchanged.
    # The additive product policy has its own finite catalog admission.
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve designated identities, policy events and reports.")
