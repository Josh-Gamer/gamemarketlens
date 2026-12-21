"""SC141. Bind one new decision after withdrawal before draft endorsement."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.recheck_catalog import verify_upgrade
from game_market_intel.storage.postgresql.recheck_upgrade import install

revision: str = "r6rc0172"
down_revision: str | Sequence[str] | None = "r6dr0171"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve both decisions and the immutable paid history.")
