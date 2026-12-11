"""SC116. Restrict language repairs to four returned groups from SC115."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.after_final_catalog import admit_catalog
from game_market_intel.storage.postgresql.after_final_upgrade import install

revision: str = "r6af0147"
down_revision: str | Sequence[str] | None = "r6be0146"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the registered readings and independent billing receipts."
    )
