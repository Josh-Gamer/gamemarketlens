"""SC147. Preserve the paid predecessor and authorize a scoped language recheck."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.recheck_transfer_catalog import verify_upgrade
from game_market_intel.storage.postgresql.recheck_transfer_upgrade import install

revision: str = "r6sr0178"
down_revision: str | Sequence[str] | None = "r6ko0177"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain the failed recheck, answers and charges.")
