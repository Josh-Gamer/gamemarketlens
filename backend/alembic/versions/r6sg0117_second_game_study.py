"""SC86. Admit one bounded quality comparison on a second saved game."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.second_game_study_catalog import admit_catalog
from game_market_intel.storage.postgresql.second_game_study_upgrade import install

revision: str = "r6sg0117"
down_revision: str | Sequence[str] | None = "r6rr0116"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
