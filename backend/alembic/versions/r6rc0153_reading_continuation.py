"""SC122. Continue one closed, unbound preview with separate accounting records."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.reading_continuation_upgrade import install

revision: str = "r6rc0153"
down_revision: str | Sequence[str] | None = "r6ra0152"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the stopped preview and the separate continuation receipts."
    )
