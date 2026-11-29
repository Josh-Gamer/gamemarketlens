"""SC89. Admit a bounded Hollow Knight study on one saved original."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.hollow_knight_study_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.hollow_knight_study_upgrade import install

revision: str = "r6hk0120"
down_revision: str | Sequence[str] | None = "r6fg0119"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
