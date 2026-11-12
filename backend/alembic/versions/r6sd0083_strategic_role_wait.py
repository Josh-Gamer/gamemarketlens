"""SC52: opt-in strategic role observation, review and closure clocks."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.strategic_wait_catalog import (
    admit_strategic_wait_catalog,
)
from game_market_intel.storage.postgresql.strategic_wait_upgrade import install

revision: str = "r6sd0083"
down_revision: str | Sequence[str] | None = "r6nr0082"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_strategic_wait_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve execution clocks, saved evidence and fees; "
        "stop new profile selection using the compatible application."
    )
