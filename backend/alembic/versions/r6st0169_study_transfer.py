"""SC138. Bind one successor to a closed acquisition and its existing claim."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.transfer_catalog import verify_upgrade
from game_market_intel.storage.postgresql.transfer_upgrade import install

revision: str = "r6st0169"
down_revision: str | Sequence[str] | None = "r6sr0168"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain study references, source permits and original ledgers.")
