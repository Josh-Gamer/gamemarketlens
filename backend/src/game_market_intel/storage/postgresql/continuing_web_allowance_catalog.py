"""SC48 continuing supplier allowance; unchanged bounded SC47 object inventory."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.event_product_catalog import event_snapshot
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v48-continuing-web"
REVISION = "r6wa0079"
# Freeze only from the restricted isolated migration and independent readback.
CONTINUING_SHA256 = "98c22fb3e27bf386d35b361b5d32e7caa1142e23d0058719ece8770d001b32c9"
CONTINUING_COMPACT_SHA256 = (
    "91c631152cd3772abd1794e51a4b92b96344e6c64fa14b07ec9afcd8947d42eb"
)


def admit_continuing_web_catalog(connection: Connection) -> None:
    if (
        not CONTINUING_COMPACT_SHA256
        or catalog_fingerprint(event_snapshot(connection, compact=True))
        != CONTINUING_COMPACT_SHA256
    ):
        raise ValueError("Continuing Web allowance catalog is incompatible.")
