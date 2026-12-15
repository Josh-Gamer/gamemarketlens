"""SC131. Observed product turns with original permissions and cleanup."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.product_observation_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.product_observation_upgrade import install

revision: str = "r6po0162"
down_revision: str | Sequence[str] | None = "r6so0161"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain provider history, custody and prior source receipts.")
