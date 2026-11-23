"""SC66 event admission for a fully reserved, unusable web response."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import snapshot

CONTRACT = "gml-security-v66-event-source-isolation"
REVISION = "r6ei0097"
FULL_SHA256 = "04ff15a76a308ace175fd0b674276f75172907ad24f759d6497cd7d55eab8159"
COMPACT_SHA256 = "ca920be025ac61a262ebdd2179d3415f212603127692b0fbf301ba47dc4237bc"


def admit_event_source_isolation_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Event source isolation catalog is incompatible.")
