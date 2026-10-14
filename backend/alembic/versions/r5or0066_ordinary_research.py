"""SC35: audited ordinary research qualification, no enrollment side effects."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    admit_ordinary_research_catalog,
)
from game_market_intel.storage.postgresql.ordinary_research_upgrade import install

revision: str = "r5or0066"
down_revision: str | Sequence[str] | None = "r6rc0065"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_ordinary_research_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Retained ordinary admission audit requires forward repair.")
