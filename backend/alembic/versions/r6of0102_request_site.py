"""SC71. Preserve and reuse a fenced HTTPS verification on one saved report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.request_site_catalog import admit_catalog
from game_market_intel.storage.postgresql.request_site_upgrade import install

revision: str = "r6of0102"
down_revision: str | Sequence[str] | None = "r6vo0101"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve original requests, source claims and saved receipts.")
