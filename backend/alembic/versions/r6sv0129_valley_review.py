"""SC98. One review graph and six bounded readings of C's saved original."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_review_catalog import admit_catalog
from game_market_intel.storage.postgresql.valley_review_upgrade import install

revision: str = "r6sv0129"
down_revision: str | Sequence[str] | None = "r6cg0128"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve accepted study receipts through a forward migration.")
