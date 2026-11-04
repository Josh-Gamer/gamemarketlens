"""SC49: bounded delayed web accounting, without renewing old execution plans."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    admit_web_wait_catalog,
)
from game_market_intel.storage.postgresql.official_web_wait_upgrade import install

revision: str = "r6wr0080"
down_revision: str | Sequence[str] | None = "r6wa0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_web_wait_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve wait history, saved content and known/unknown fees; "
        "disable new admission and claims through the compatible application."
    )
