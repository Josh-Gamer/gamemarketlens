"""SC115. Compare two originals under fixed fee and reading limits."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.blind_editions_upgrade import install

revision: str = "r6be0146"
down_revision: str | Sequence[str] | None = "r6lf0145"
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
