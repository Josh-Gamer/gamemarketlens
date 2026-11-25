"""SC77. Enable controlled library price acquisition after separate adoption."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.formal_price_refresh_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.formal_price_refresh_upgrade import install

revision: str = "r6fp0108"
down_revision: str | Sequence[str] | None = "r6qf0107"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve existing price versions, reservations and unresolved dispatches."
    )
