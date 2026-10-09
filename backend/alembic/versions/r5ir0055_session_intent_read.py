"""Return empty for an ended confirmation only after current-session validation."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.session_intent_read_upgrade import install
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    admit_source_schedule_catalog,
)

revision: str = "r5ir0055"
down_revision: str | Sequence[str] | None = "r6ss0054"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_source_schedule_catalog(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text("SELECT gmi.password_policy_lock()"))
    connection.execute(
        text("""
DO $quiescent$ BEGIN
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Close and drain before session read migration.'; END IF;
END $quiescent$;
""")
    )
    install(connection)


def downgrade() -> None:
    raise RuntimeError("Preserve confirmation and session history; use forward repair.")
