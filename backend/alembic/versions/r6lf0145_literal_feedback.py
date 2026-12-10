"""SC114. Bind one literal Steam comparison to a separate receipt."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.literal_feedback_upgrade import install

revision: str = "r6lf0145"
down_revision: str | Sequence[str] | None = "r6qf0144"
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
