"""SC145. Carry the closed comparison up to one paid invalid review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.review_transfer_catalog import verify_upgrade
from game_market_intel.storage.postgresql.review_transfer_upgrade import install

revision: str = "r6rt0176"
down_revision: str | Sequence[str] | None = "r6it0175"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain all historical references and paid review evidence.")
