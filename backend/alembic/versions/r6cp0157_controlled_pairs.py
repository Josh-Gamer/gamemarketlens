"""SC126. Closed-by-default registered comparisons and independent reviews."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.evaluation_catalog import verify_upgrade
from game_market_intel.storage.postgresql.evaluation_upgrade import install

revision: str = "r6cp0157"
down_revision: str | Sequence[str] | None = "r6ce0156"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain study materials, decisions and accounting.")
