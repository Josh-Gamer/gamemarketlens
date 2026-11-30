"""SC97. Pin one three-game accounting window to C's saved originals."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.cohort_study_catalog import admit_catalog
from game_market_intel.storage.postgresql.cohort_study_upgrade import install

revision: str = "r6cg0128"
down_revision: str | Sequence[str] | None = "r6re0127"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve accepted study receipts through a forward migration.")
