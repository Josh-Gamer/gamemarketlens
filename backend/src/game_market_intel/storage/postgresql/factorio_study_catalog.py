"""Admit the fixed Factorio study on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.factorio_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6fg0119"
FULL_SHA256 = "e638559d129a0bda6968b45f378822ed2a278514eec1dc01c00bef40e6f536ee"
COMPACT_SHA256 = "def771c0625bd2137c1f00fc6892781aeae4e175c0216dd78f4aa7841e57faf0"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Factorio study accounting catalog differs.")
