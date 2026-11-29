"""SC94. Bind one four-item Simplified Chinese repair to the closed reviews."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.hollow_simplified_study_catalog import (
    admit_catalog,
)
from game_market_intel.storage.postgresql.hollow_simplified_study_upgrade import (
    install,
)

revision: str = "r6sf0125"
down_revision: str | Sequence[str] | None = "r6tf0124"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve study receipts through a verified forward migration.")
