"""SC73. Account for the fixed batch of independent quality reviews."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.quality_study_catalog import admit_catalog
from game_market_intel.storage.postgresql.quality_study_upgrade import install

revision: str = "r6qr0104"
down_revision: str | Sequence[str] | None = "r6md0103"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve reviewer reservations, receipts and their audit.")
