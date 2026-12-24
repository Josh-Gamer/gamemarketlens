"""SC154. Preserve the failed handoff and permit one restricted successor."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.citation_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.citation_recovery_upgrade import install

revision: str = "r6cy0185"
down_revision: str | Sequence[str] | None = "r6cr0184"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep both original and successor records intact.")
