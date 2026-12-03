"""SC103. Bind four targeted language reviews to C's settled original ballots."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.scoped_final_catalog import admit_catalog
from game_market_intel.storage.postgresql.scoped_final_upgrade import install

revision: str = "r6sf0134"
down_revision: str | Sequence[str] | None = "r6vr0133"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve review receipts and ledger records in a forward migration."
    )
