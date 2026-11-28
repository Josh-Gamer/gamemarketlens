"""SC82. Register only the two approved post-review accounting operations."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.postreview_catalog import admit_catalog
from game_market_intel.storage.postgresql.postreview_upgrade import install

revision: str = "r6pr0113"
down_revision: str | Sequence[str] | None = "r6er0112"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
