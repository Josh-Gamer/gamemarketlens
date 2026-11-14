"""SC54: owned same-scope commercial request preparation."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.commercial_regeneration_catalog import (
    admit_commercial_regeneration_catalog,
)
from game_market_intel.storage.postgresql.commercial_regeneration_upgrade import install

revision: str = "r6cr0085"
down_revision: str | Sequence[str] | None = "r6es0084"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_commercial_regeneration_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve parent and child reports, saved sources and fees; "
        "disable new C admission using the compatible application."
    )
