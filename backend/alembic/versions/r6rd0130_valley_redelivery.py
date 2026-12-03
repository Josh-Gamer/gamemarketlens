"""SC99. Permit one additional delivery without reopening the closed study."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_redelivery_catalog import admit_catalog
from game_market_intel.storage.postgresql.valley_redelivery_upgrade import install

revision: str = "r6rd0130"
down_revision: str | Sequence[str] | None = "r6sv0129"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the original claims and redelivery audit in a forward migration."
    )
