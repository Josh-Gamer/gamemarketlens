"""SC121. Reuse the two closed amendment chains in one bounded reading window."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.saved_reading_amendment_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.saved_reading_amendment_upgrade import install

revision: str = "r6ra0152"
down_revision: str | Sequence[str] | None = "r6rd0151"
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
