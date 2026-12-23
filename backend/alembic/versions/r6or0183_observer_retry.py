"""SC152. Bind one successor after an unsigned second-lane proposal."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.observer_retry_catalog import verify_upgrade
from game_market_intel.storage.postgresql.observer_retry_upgrade import install

revision: str = "r6or0183"
down_revision: str | Sequence[str] | None = "r6sl0182"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep prior claim fences and source occupations intact.")
