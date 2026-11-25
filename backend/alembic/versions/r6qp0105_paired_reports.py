"""SC74. Account for the paired synthetic report experiment."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.paired_report_catalog import admit_catalog
from game_market_intel.storage.postgresql.paired_report_upgrade import install

revision: str = "r6qp0105"
down_revision: str | Sequence[str] | None = "r6qr0104"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve reviewer reservations, receipts and their audit.")
