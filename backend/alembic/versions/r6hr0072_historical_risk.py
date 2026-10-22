"""SC41: audited historical risk closure; actual cost stays unknown."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.historical_risk_catalog import (
    admit_historical_risk_catalog,
)
from game_market_intel.storage.postgresql.historical_risk_upgrade import install

revision: str = "r6hr0072"
down_revision: str | Sequence[str] | None = "r6mc0071"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_historical_risk_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve audit and unknown usage; restore approved holds "
        "through the guarded operator command."
    )
