"""Frozen SC24 admission; the complete SC23 predecessor remains independent."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.session_intent_read_upgrade import CONTRACT
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    source_schedule_snapshot,
)

SESSION_INTENT_CONTRACT = CONTRACT
# Isolated PostgreSQL18.6 migration/rollback and preserved-data projection.
SESSION_INTENT_SHA256 = (
    "8577e8c6f36de8b082750d61e43ec3ebd1b8f6a41a7269740857b6d70ebb45f3"
)


def admit_session_intent_catalog(connection: Connection) -> None:
    if (
        not SESSION_INTENT_SHA256
        or catalog_fingerprint(source_schedule_snapshot(connection))
        != SESSION_INTENT_SHA256
    ):
        raise ValueError("Session confirmation read catalog is incompatible.")
    admit(connection)
