"""SC55 fixed root role waits, without new objects or persistent privileges."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v55-root-wait"
REVISION = "r6rw0086"
# Freeze only after restricted isolated installation and independent readback.
ROOT_WAIT_SHA256 = "a8481462004f778b7b11a04ad1dd7ab43f3c46db54ef252dcc7e25cbb8c4c590"
ROOT_WAIT_COMPACT_SHA256 = (
    "9bf84ed411e531464dc39ee6f356fca347b2dae0dcefe010ce2067ccd2d861f4"
)


def admit_root_wait_catalog(connection: Connection) -> None:
    if (
        not ROOT_WAIT_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != ROOT_WAIT_COMPACT_SHA256
    ):
        raise ValueError("Root wait catalog is incompatible.")
