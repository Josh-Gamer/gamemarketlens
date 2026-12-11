"""SC120. Deliver three settled editions without reopening a financial window."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.closed_edition_reading_upgrade import install

revision: str = "r6rd0151"
down_revision: str | Sequence[str] | None = "r6rh0150"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the registered readings and independent billing receipts."
    )
