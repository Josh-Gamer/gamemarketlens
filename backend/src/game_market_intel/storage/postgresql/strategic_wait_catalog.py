"""SC52 strategic role waits; no new objects, privileges or retained-data edits."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v52-strategic-wait"
REVISION = "r6sd0083"
# Freeze only after restricted isolated installation and independent readback.
WAIT_SHA256 = "2c34f64458c6a699eb0026a09fc6e3c11bc108b2eed9fead7b2c46d6216f116f"
WAIT_COMPACT_SHA256 = "ab5539a3a24cadc730d74448942314e265c62390d1a1267e4aa5784375d7d0ef"


def admit_strategic_wait_catalog(connection: Connection) -> None:
    if (
        not WAIT_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != WAIT_COMPACT_SHA256
    ):
        raise ValueError("Strategic wait catalog is incompatible.")
