"""SC46: bound commercial source journals, allowance and saved evidence."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    admit_commercial_catalog,
)
from game_market_intel.storage.postgresql.commercial_product_upgrade import install

revision: str = "r6gc0077"
down_revision: str | Sequence[str] | None = "r6po0076"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_commercial_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve commercial evidence, supplier allowance and fee recovery; "
        "disable new commercial plans using the compatible application."
    )
