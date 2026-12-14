"""SC127. Restricted, verified source results for resumable paired collection."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.source_checkpoint_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.source_checkpoint_upgrade import install

revision: str = "r6sp0158"
down_revision: str | Sequence[str] | None = "r6cp0157"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain restricted source custody and prior receipts.")
