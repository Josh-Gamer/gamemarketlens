"""SC76. Account for one receipt-linked follow-up to the closed quality trial."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.paired_followup_catalog import admit_catalog
from game_market_intel.storage.postgresql.paired_followup_upgrade import install

revision: str = "r6qf0107"
down_revision: str | Sequence[str] | None = "r6pr0106"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve settled and unresolved follow-up reservations.")
