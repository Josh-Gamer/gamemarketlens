"""SC28: audited restoration of disabled ordinary accounts; no automatic activation."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.account_restoration_catalog import (
    admit_restoration_catalog,
)
from game_market_intel.storage.postgresql.account_restoration_upgrade import install

revision: str = "r4ar0059"
down_revision: str | Sequence[str] | None = "r6cp0058"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_restoration_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Account restoration audit requires forward repair.")
