"""SC78. Bind each official-site check before testing the job's execution right."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.site_claim_catalog import admit_catalog
from game_market_intel.storage.postgresql.site_claim_upgrade import install

revision: str = "r6ob0109"
down_revision: str | Sequence[str] | None = "r6fp0108"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve active jobs, site claims, saved reports and receipts.")
