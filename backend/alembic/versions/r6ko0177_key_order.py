"""SC146. Bind one independently verified key-order recovery to the paid review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.key_order_catalog import verify_upgrade
from game_market_intel.storage.postgresql.key_order_upgrade import install

revision: str = "r6ko0177"
down_revision: str | Sequence[str] | None = "r6rt0176"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain the original review, recovery and historical charges.")
