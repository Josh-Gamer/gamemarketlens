"""SC54 parent report custody; no new objects, privileges or retained-data edits."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v54-commercial-regeneration"
REVISION = "r6cr0085"
# Freeze from restricted isolated installation and independent full/compact parity.
REGENERATION_SHA256 = "5c86acd1829b688072ec6bc7ef211edfad92481cdff118b90d780e102a254932"
REGENERATION_COMPACT_SHA256 = (
    "ead1e00a24d5a7cb3466e6dba78486b1513d4b1102b011458e8b4f4e4fbbd2ba"
)


def admit_commercial_regeneration_catalog(connection: Connection) -> None:
    if (
        not REGENERATION_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != REGENERATION_COMPACT_SHA256
    ):
        raise ValueError("Commercial regeneration catalog is incompatible.")
