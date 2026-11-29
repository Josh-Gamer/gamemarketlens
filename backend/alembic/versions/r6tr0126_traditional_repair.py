"""SC95. Review three disputed readings from the closed Traditional Chinese final."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.traditional_repair_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.traditional_repair_upgrade import (
    install,
)

revision: str = "r6tr0126"
down_revision: str | Sequence[str] | None = "r6sf0125"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
