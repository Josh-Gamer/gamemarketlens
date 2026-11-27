"""SC79. Seal receipt lookup times to the request's original policy and clocks."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.late_usage_wait_catalog import admit_catalog
from game_market_intel.storage.postgresql.late_usage_wait_upgrade import install

revision: str = "r6uw0110"
down_revision: str | Sequence[str] | None = "r6ob0109"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve sealed schedules, checkpoints and usage receipts.")
