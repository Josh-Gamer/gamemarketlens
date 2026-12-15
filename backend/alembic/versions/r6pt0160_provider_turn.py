"""SC129. Separate discovery permissions and read-only aggregate evidence."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.provider_catalog import (
    verify_upgrade,
)
from game_market_intel.storage.postgresql.provider_upgrade import install

revision: str = "r6pt0160"
down_revision: str | Sequence[str] | None = "r6al0159"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    verify_upgrade(connection)


def downgrade() -> None:
    raise RuntimeError("Retain provider history, custody and prior source receipts.")
