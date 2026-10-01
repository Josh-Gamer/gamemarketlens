"""Explicit issuer cutover preserving accounts, reports and security history."""

from collections.abc import Sequence

from alembic import op
from game_market_intel.storage.postgresql.issuer_cutover import (
    PLAN_ATTRIBUTE,
    migrate_issuer,
)

revision: str = "r5ic0031"
down_revision: str | Sequence[str] | None = "r4pa0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_context().as_sql:
        raise RuntimeError("Issuer cutover requires an explicit online inventory.")
    migrate_issuer(
        op.get_bind(), op.get_context().config.attributes.get(PLAN_ATTRIBUTE)
    )


def downgrade() -> None:
    raise RuntimeError(
        "Issuer cutover requires reviewed forward repair; keep revocations."
    )
