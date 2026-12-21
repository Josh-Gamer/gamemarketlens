"""SC140. Reference the independently endorsed third answer once."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.draft_catalog import verify_upgrade
from game_market_intel.storage.postgresql.draft_upgrade import install

revision: str = "r6dr0171"
down_revision: str | Sequence[str] | None = "r6ac0170"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain draft history, custody and ledgers.")
