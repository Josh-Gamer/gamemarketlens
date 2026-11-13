"""SC53 event subject custody; no new objects, privileges or retained-data edits."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v53-event-semantics"
REVISION = "r6es0084"
# Freeze from restricted isolated installation and independent full/compact parity.
SEMANTIC_SHA256 = "7310d6229c0b3bbb77419a8de13b131e2fc673d83f1f89356ada9cd2d620b871"
SEMANTIC_COMPACT_SHA256 = (
    "b709c45b9a89c5fd08547b1adf504400c64c4f9f2193fb4ae3ae086a5267a891"
)


def admit_event_semantic_catalog(connection: Connection) -> None:
    if (
        not SEMANTIC_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != SEMANTIC_COMPACT_SHA256
    ):
        raise ValueError("Event semantic catalog is incompatible.")
