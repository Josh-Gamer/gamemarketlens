"""Admit the one-report study without widening any role's grants."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.reader_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6rf0115"
FULL_SHA256 = "153f93e1db8f8a723553e2e5f3d996e51ffea7630e44e21807086a5d128457f7"
COMPACT_SHA256 = "2068ccc414e4d5702303d4613e6a9b2e3b06f433738bc2c2f35c0bdcf42b4960"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Reader final accounting catalog differs.")
