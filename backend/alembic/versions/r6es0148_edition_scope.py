"""SC117. Limit reconsideration to two previously returned statements."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.edition_scope_catalog import admit_catalog
from game_market_intel.storage.postgresql.edition_scope_upgrade import install

revision: str = "r6es0148"
down_revision: str | Sequence[str] | None = "r6af0147"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve the registered readings and independent billing receipts."
    )
