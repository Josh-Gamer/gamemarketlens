"""SC85. Admit two independent item reviews of one saved report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.reader_row_catalog import admit_catalog
from game_market_intel.storage.postgresql.reader_row_upgrade import install

revision: str = "r6rr0116"
down_revision: str | Sequence[str] | None = "r6rf0115"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
