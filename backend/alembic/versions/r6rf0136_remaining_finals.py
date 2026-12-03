"""Bind four targeted language finals and permit their revised editions."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.remaining_finals_catalog import admit_catalog
from game_market_intel.storage.postgresql.remaining_finals_upgrade import install

revision: str = "r6rf0136"
down_revision: str | Sequence[str] | None = "r6rd0135"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve review expenses, decisions and delivery receipts.")
