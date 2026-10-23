"""SC42: durable image outcomes, task fences and unused-allowance recovery."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.durable_artwork_upgrade import install

revision: str = "r6da0073"
down_revision: str | Sequence[str] | None = "r6hr0072"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_artwork_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve image receipts, original claims and custody; "
        "disable new preparation using the compatible application."
    )
