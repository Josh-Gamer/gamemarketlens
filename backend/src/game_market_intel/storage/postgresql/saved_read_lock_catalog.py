"""SC57 saved-reader shared locks with unchanged exclusive mutation guards."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v57-saved-read-locks"
REVISION = "r6sr0088"
SAVED_READ_SHA256 = "f8f04aa611846be843ac56e1e77e4491590e92949d1ada1d437ebec8693cf9f8"
SAVED_READ_COMPACT_SHA256 = (
    "76540d6da95c65acfcf2ba94e01d9949ddd598683e853d9bd09dd12f32525890"
)


def admit_saved_read_catalog(connection: Connection) -> None:
    if (
        not SAVED_READ_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != SAVED_READ_COMPACT_SHA256
    ):
        raise ValueError("Saved read catalog is incompatible.")
