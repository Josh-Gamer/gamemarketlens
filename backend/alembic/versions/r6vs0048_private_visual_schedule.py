"""Add deadline metadata without changing SC17, existing data or custody."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.model_queue_catalog import (
    admit_model_queue_catalog,
)
from game_market_intel.storage.postgresql.private_visual_schedule import DDL

revision: str = "r6vs0048"
down_revision: str | Sequence[str] | None = "r4fq0047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    admit_model_queue_catalog(op.get_bind())
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(DDL)
    op.execute("REVOKE ALL ON FUNCTION gmi.next_private_visual_expiry() FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.next_private_visual_expiry() "
        "TO gmi_authenticated_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the adopted visual cleanup schedule; use forward repair."
    )
