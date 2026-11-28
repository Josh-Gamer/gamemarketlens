"""Admit the one-report study without widening any role's grants."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.postreview_catalog import snapshot as snapshot
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sq0114"
FULL_SHA256 = "e6f3b0beec246a6f199791d86aeeec6318f3c8bcb3563f8086aa559991ad8d97"
COMPACT_SHA256 = "306a51883f11161378819b3973e0239b061304be09ffa0228d2a30913544b388"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Saved study accounting catalog differs.")
