"""SC90. Admit the three bound reader-language finals."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.hollow_final_study_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.hollow_final_study_upgrade import install

revision: str = "r6lf0121"
down_revision: str | Sequence[str] | None = "r6hk0120"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
