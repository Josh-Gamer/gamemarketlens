"""SC37: versioned strategic timing without changing old plans or fees."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.strategy_timing_catalog import (
    admit_strategy_timing_catalog,
)
from game_market_intel.storage.postgresql.strategy_timing_upgrade import install

revision: str = "r6st0068"
down_revision: str | Sequence[str] | None = "r6pe0067"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_strategy_timing_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Bound strategy plans and fees require forward repair.")
