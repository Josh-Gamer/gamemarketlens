"""SC156. One registered successor with a retained, sealed source history."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.registered_recovery_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.registered_recovery_upgrade import install

revision: str = "r6rg0187"
down_revision: str | Sequence[str] | None = "r6dr0186"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep the withdrawn registration and the signed source history.")
