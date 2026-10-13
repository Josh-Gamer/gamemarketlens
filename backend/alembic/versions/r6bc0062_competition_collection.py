"""SC31: source/model lifecycle and protected saved competition artifacts."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.competition_catalog import (
    admit_competition_catalog,
)
from game_market_intel.storage.postgresql.competition_upgrade import install

revision: str = "r6bc0062"
down_revision: str | Sequence[str] | None = "r1bc0061"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_competition_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Competition source, fee and audit history require forward repair."
    )
