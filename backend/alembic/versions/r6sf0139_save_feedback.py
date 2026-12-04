"""Bind one narrowed Traditional Chinese review to the settled parent."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.save_feedback_catalog import admit_catalog
from game_market_intel.storage.postgresql.save_feedback_upgrade import install

revision: str = "r6sf0139"
down_revision: str | Sequence[str] | None = "r6ar0138"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the original report, paid receipts and delivery records."
    )
