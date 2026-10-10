"""Versioned 60-minute research sessions; adoption remains an operator action."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.session_idle60_upgrade import install
from game_market_intel.storage.postgresql.session_intent_read_catalog import (
    admit_session_intent_catalog,
)

revision: str = "r5si0056"
down_revision: str | Sequence[str] | None = "r5ir0055"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_session_intent_catalog(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(
        text("""
DO $quiescent$ BEGIN
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Close and drain before idle60 migration.'; END IF;
END $quiescent$;
""")
    )
    install(connection)


def downgrade() -> None:
    raise RuntimeError(
        "Preserve policy/session history; use compatible forward repair."
    )
