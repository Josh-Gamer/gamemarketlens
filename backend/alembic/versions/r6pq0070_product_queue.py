"""SC39: durable product jobs, closed until separate runtime adoption."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.product_queue_catalog import (
    admit_product_queue_catalog,
)
from game_market_intel.storage.postgresql.product_queue_upgrade import install

revision: str = "r6pq0070"
down_revision: str | Sequence[str] | None = "r6sv0069"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_product_queue_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Durable product inputs, results and fees require forward repair."
    )
