"""SC51: owner-scoped retained news references during background recovery."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.news_recovery_catalog import (
    admit_news_recovery_catalog,
)
from game_market_intel.storage.postgresql.news_recovery_upgrade import install

revision: str = "r6nr0082"
down_revision: str | Sequence[str] | None = "r6wv0081"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_news_recovery_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve saved evidence, recovery history and unknown fees; "
        "close new admission and claims through the compatible application."
    )
