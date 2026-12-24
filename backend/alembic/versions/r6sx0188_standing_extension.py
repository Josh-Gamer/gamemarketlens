"""SC157. Preserve the original period and require explicit renewal evidence."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.standing_extension_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.standing_extension_upgrade import install

revision: str = "r6sx0188"
down_revision: str | Sequence[str] | None = "r6rg0187"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve renewal evidence and prior provider receipts.")
