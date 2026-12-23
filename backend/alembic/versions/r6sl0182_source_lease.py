"""SC151. Bound fresh acquisition leases for the second study lane."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.source_lease_catalog import verify_upgrade
from game_market_intel.storage.postgresql.source_lease_upgrade import install

revision: str = "r6sl0182"
down_revision: str | Sequence[str] | None = "r6lr0181"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Keep prior claim fences and source occupations intact.")
