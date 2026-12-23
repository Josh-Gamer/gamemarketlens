"""SC149. Reference one sealed pair for the next subject and blind review."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.sealed_pair_catalog import verify_upgrade
from game_market_intel.storage.postgresql.sealed_pair_upgrade import install

revision: str = "r6sp0180"
down_revision: str | Sequence[str] | None = "r6cd0179"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain the sealed pair, its references and all settlements.")
