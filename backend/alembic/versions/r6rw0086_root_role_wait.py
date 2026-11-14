"""SC55: explicit root role waits on newly bound product requests."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.root_wait_catalog import (
    admit_root_wait_catalog,
)
from game_market_intel.storage.postgresql.root_wait_upgrade import install

revision: str = "r6rw0086"
down_revision: str | Sequence[str] | None = "r6cr0085"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_root_wait_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Keep bound request clocks, saved results and unknown fees; "
        "disable new root wait selection using the compatible application."
    )
