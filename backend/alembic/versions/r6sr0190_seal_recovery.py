"""SC159. Resume only after a signed, unsealed comparison."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.seal_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.seal_recovery_upgrade import install

revision: str = "r6sr0190"
down_revision: str | Sequence[str] | None = "r6or0189"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the withdrawn tickets and the unique successor.")
