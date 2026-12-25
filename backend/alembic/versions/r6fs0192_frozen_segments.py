"""SC161. Carry verified control inputs and account for the rejected review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.frozen_segments_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.frozen_segments_upgrade import install

revision: str = "r6fs0192"
down_revision: str | Sequence[str] | None = "r6th0191"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve frozen inputs, the citation refusal and all charges.")
