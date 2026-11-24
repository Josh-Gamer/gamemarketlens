"""SC72. Link saved market comparisons to both owned originals."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.market_version_catalog import admit_catalog
from game_market_intel.storage.postgresql.market_version_upgrade import install

revision: str = "r6md0103"
down_revision: str | Sequence[str] | None = "r6of0102"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve original reports and saved difference versions.")
