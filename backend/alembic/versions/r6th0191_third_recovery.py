"""SC160. Reuse the three settled controls for a new inventory review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.third_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.third_recovery_upgrade import install

revision: str = "r6th0191"
down_revision: str | Sequence[str] | None = "r6sr0190"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the signed comparison and every original settlement.")
