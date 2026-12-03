"""SC101. One bounded review of three comments in C's saved Stardew report."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import install

revision: str = "r6vq0132"
down_revision: str | Sequence[str] | None = "r6pf0131"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the three-comment trial and its accounting in a forward migration."
    )
