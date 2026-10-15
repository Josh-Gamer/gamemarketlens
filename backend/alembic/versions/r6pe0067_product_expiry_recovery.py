"""SC36: restore expired product maintenance before provider-recovery gating."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.product_expiry_recovery_catalog import (
    admit_product_expiry_catalog,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_upgrade import install

revision: str = "r6pe0067"
down_revision: str | Sequence[str] | None = "r5or0066"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_product_expiry_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserved product recovery evidence requires forward repair.")
