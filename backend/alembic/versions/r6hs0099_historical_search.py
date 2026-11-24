"""SC68. Admit a single audited historical search budget disposition."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.historical_search_catalog import (
    admit_historical_search_catalog,
)
from game_market_intel.storage.postgresql.historical_search_upgrade import install

revision: str = "r6hs0099"
down_revision: str | Sequence[str] | None = "r6ds0098"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_historical_search_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the financial disposition, custody and original day.")
