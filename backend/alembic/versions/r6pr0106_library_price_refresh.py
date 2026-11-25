"""SC75. Store a bounded fresh price observation linked to one saved report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.price_refresh_catalog import admit_catalog
from game_market_intel.storage.postgresql.price_refresh_upgrade import install

revision: str = "r6pr0106"
down_revision: str | Sequence[str] | None = "r6qp0105"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve price observations and dispatch history.")
