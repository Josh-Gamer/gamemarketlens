"""SC118. Bind prepublication language reviews to closed shared decisions."""

from collections.abc import Sequence

from game_market_intel.storage.postgresql.prepublication_catalog import admit_catalog

from alembic import op
from game_market_intel.storage.postgresql.prepublication_upgrade import install

revision: str = "r6pd0149"
down_revision: str | Sequence[str] | None = "r6es0148"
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
