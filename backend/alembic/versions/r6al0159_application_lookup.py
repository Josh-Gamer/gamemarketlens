"""SC128. One dormant, controlled discovery turn with dedicated cleanup."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.lookup_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.lookup_upgrade import install

revision: str = "r6al0159"
down_revision: str | Sequence[str] | None = "r6sp0158"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain lookup history, custody and prior source receipts.")
