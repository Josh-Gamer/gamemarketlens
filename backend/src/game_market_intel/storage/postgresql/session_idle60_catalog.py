"""Frozen SC25 catalog; no runtime learning or predecessor fallback."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.session_idle60_transition_sql import CONTRACT
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    source_schedule_snapshot,
)

SESSION_IDLE60_CONTRACT = CONTRACT
# PostgreSQL18.6: fourteen function bodies and four constraint definitions only.
# Owners, grants, RLS, triggers, indexes and all pre-existing data are unchanged.
SESSION_IDLE60_SHA256 = (
    "09893aa4959f9a5271dc72b895cc51e579515e630a67940446b4ca16626b5133"
)


def admit_session_idle60_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(source_schedule_snapshot(connection))
        != SESSION_IDLE60_SHA256
    ):
        raise ValueError("Session idle60 catalog is incompatible.")
    admit(connection)
