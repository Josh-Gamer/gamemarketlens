"""SC60. Bind selected-game website declarations to the existing C policy."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.official_site_catalog import (
    admit_selected_sites_catalog,
)
from game_market_intel.storage.postgresql.official_site_install import install

revision: str = "r6os0091"
down_revision: str | Sequence[str] | None = "r4mf0089"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_selected_sites_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the previous discovery policy. Retain saved source and fee evidence."
    )
