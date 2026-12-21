"""SC143. Permit a single further association after three closed reviews."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.revisit_catalog import verify_upgrade
from game_market_intel.storage.postgresql.revisit_upgrade import install

revision: str = "r6rv0174"
down_revision: str | Sequence[str] | None = "r6rr0173"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve all decisions and the immutable paid history.")
