"""SC125. Compare original and reviewed first editions for two saved reports."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.coverage_editions_catalog import admit_catalog
from game_market_intel.storage.postgresql.coverage_editions_upgrade import install

revision: str = "r6ce0156"
down_revision: str | Sequence[str] | None = "r6rr0155"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Retain all closed windows and their original accounting.")
