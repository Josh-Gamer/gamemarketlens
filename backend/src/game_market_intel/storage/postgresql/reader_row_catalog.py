"""Admit the two-item reader review without widening any role's grants."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.reader_row_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6rr0116"
FULL_SHA256 = "d0a968ad0476d1cf949fb45553431df27ac8fdefc744f197f18d865988acb7f6"
COMPACT_SHA256 = "c07f9a62517f6fa4c8bc924a60c51063715e2e21bdaa6f20bec103009c901ade"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Reader item accounting catalog differs.")
