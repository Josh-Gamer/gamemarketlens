"""SC57: parallel saved reads without relaxing mutation or revocation guards."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.saved_read_lock_catalog import (
    admit_saved_read_catalog,
)
from game_market_intel.storage.postgresql.saved_read_lock_upgrade import install

revision: str = "r6sr0088"
down_revision: str | Sequence[str] | None = "r6pr0087"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_saved_read_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve reports, sessions, fees and audit; stop admission and retain "
        "the compatible schema for recovery."
    )
