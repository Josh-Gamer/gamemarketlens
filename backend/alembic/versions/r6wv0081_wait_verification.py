"""SC50: bounded password verification during source accounting waits."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.wait_verification_catalog import (
    admit_wait_verification_catalog,
)
from game_market_intel.storage.postgresql.wait_verification_upgrade import install

revision: str = "r6wv0081"
down_revision: str | Sequence[str] | None = "r6wr0080"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_wait_verification_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve verification, wait history, saved content and fees; "
        "close new admission and claims through the compatible application."
    )
