"""SC139. Budget the lease on new transferred acquisitions."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.acquisition_catalog import verify_upgrade
from game_market_intel.storage.postgresql.acquisition_upgrade import install

revision: str = "r6ac0170"
down_revision: str | Sequence[str] | None = "r6st0169"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain lease history, custody and ledgers.")
