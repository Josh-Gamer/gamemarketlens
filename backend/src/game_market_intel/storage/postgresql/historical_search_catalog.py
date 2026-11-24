"""SC68, one historical financial disposition with unchanged catalog topology."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.device_session_catalog import snapshot
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v68-historical-search"
REVISION = "r6hs0099"
FULL_SHA256 = "acc46d05a7f61d48bf674285a99f24f28034ce36da22a6a406f20ba4ff30de16"
COMPACT_SHA256 = "b6f4d0659106367c93640d7bc88b87c3c188fdbe296b0a371430170bf5ed0c32"


def admit_historical_search_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Historical search accounting catalog is incompatible.")
