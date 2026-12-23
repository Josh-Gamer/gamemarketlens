"""SC150. Constrain one replacement after an unconfirmed price lookup."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.lookup_retry_catalog import verify_upgrade
from game_market_intel.storage.postgresql.lookup_retry_upgrade import install

revision: str = "r6lr0181"
down_revision: str | Sequence[str] | None = "r6sp0180"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain the unresolved lookup and all previous occupations.")
