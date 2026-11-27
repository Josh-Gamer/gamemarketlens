"""SC80. Independently discover and reconcile terminal source reservations."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.closed_web_fee_catalog import admit_catalog
from game_market_intel.storage.postgresql.closed_web_fee_upgrade import install

revision: str = "r6cf0111"
down_revision: str | Sequence[str] | None = "r6uw0110"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve original charges, usage receipts and financial audit.")
