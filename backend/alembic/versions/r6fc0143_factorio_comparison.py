"""Bind two corrected Factorio language findings to the original paid decisions."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.factorio_comparison_upgrade import install

revision: str = "r6fc0143"
down_revision: str | Sequence[str] | None = "r6fs0142"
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
