"""SC144. Link a signed inventory only after an unsent reservation release."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.inventory_transfer_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.inventory_transfer_upgrade import install

revision: str = "r6it0175"
down_revision: str | Sequence[str] | None = "r6rv0174"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain every signed inventory, release and linked decision.")
