"""SC34: continuing internal policies and report-owned snapshot/image custody."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.report_custody_catalog import (
    admit_report_custody_catalog,
)
from game_market_intel.storage.postgresql.report_custody_upgrade import install

revision: str = "r6rc0065"
down_revision: str | Sequence[str] | None = "r6ar0064"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    install(connection)
    admit_report_custody_catalog(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Retained continuing policies and reports require forward repair."
    )
