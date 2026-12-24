"""SC158. A single checked successor for the stopped Operator handoff."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.operator_recovery_upgrade import install

revision: str = "r6or0189"
down_revision: str | Sequence[str] | None = "r6sx0188"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve the withdrawn tickets and the unique successor.")
