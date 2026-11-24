"""SC70. Admit verified HTTPS counterparts of saved HTTP site declarations."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.verified_site_catalog import admit_catalog
from game_market_intel.storage.postgresql.verified_site_upgrade import install

revision: str = "r6vo0101"
down_revision: str | Sequence[str] | None = "r6rr0100"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve saved declarations, evidence and original fee records."
    )
