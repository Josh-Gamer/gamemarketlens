"""SC33: uniform policy and request-bound automatic A/B plans."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.automatic_research_catalog import (
    admit_automatic_research_catalog,
)
from game_market_intel.storage.postgresql.automatic_research_upgrade import install

revision: str = "r6ar0064"
down_revision: str | Sequence[str] | None = "r6bp0063"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_automatic_research_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Retained automatic plans require forward repair.")
