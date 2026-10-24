"""SC43: bound C collection, publication and per-phase execution custody."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.news_product_catalog import admit_news_catalog
from game_market_intel.storage.postgresql.news_product_upgrade import install

revision: str = "r6np0074"
down_revision: str | Sequence[str] | None = "r6da0073"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_news_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve C evidence, phase receipts and fee recovery; "
        "disable new C plans using the compatible application."
    )
