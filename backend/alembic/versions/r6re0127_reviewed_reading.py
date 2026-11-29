"""SC96. Read three verified language editions of one owned report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.reviewed_reading_catalog import admit_catalog
from game_market_intel.storage.postgresql.reviewed_reading_upgrade import install

revision: str = "r6re0127"
down_revision: str | Sequence[str] | None = "r6tr0126"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve saved reading editions through a verified forward migration."
    )
