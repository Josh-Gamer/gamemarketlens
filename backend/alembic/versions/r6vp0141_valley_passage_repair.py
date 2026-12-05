"""Bind one farm translation review and three revised Stardew Valley readings."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.valley_passage_upgrade import install

revision: str = "r6vp0141"
down_revision: str | Sequence[str] | None = "r6re0140"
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
