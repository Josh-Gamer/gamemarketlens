"""Bind one complete player quotation to its original and three previous votes."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.qualified_feedback_upgrade import install

revision: str = "r6qf0144"
down_revision: str | Sequence[str] | None = "r6fc0143"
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
