"""SC83. Admit eight bounded quality-study operations for one saved report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.saved_study_catalog import admit_catalog
from game_market_intel.storage.postgresql.saved_study_upgrade import install

revision: str = "r6sq0114"
down_revision: str | Sequence[str] | None = "r6pr0113"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
