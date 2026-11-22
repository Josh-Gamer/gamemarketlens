"""Admit the exact catalog supporting reservation-backed event analysis."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v62-event-funding"
REVISION = "r6ef0093"
FUNDING_SHA256 = "87dd7b0a1ed83e564d6e013f574b20ae2b11c70559288cf448b3c5a3bead4f35"
FUNDING_COMPACT_SHA256 = (
    "e4694af6d879a797e64062a299aa0eaf0f923c38d5c8a4805948a021c2379c10"
)


def admit_event_funding_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != FUNDING_COMPACT_SHA256
    ):
        raise ValueError("Event funding catalog is incompatible.")
