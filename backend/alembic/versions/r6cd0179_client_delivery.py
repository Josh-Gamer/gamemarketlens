"""SC148. Bind authenticated receiving evidence before closing product slots."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.standing_delivery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.standing_delivery_upgrade import install

revision: str = "r6cd0179"
down_revision: str | Sequence[str] | None = "r6sr0178"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain delivery proofs and outstanding confirmations.")
