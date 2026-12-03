"""Compare two saved reading editions of four settled language reviews."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.scoped_reading_catalog import admit_catalog
from game_market_intel.storage.postgresql.scoped_reading_upgrade import install

revision: str = "r6rd0135"
down_revision: str | Sequence[str] | None = "r6sf0134"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve reading claims and their delivery receipts.")
