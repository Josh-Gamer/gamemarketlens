"""Bind three original reports, their first language finals and reading quotas."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.first_editions_catalog import admit_catalog
from game_market_intel.storage.postgresql.first_editions_upgrade import install

revision: str = "r6fe0137"
down_revision: str | Sequence[str] | None = "r6rf0136"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve review expenses, decisions and delivery receipts.")
