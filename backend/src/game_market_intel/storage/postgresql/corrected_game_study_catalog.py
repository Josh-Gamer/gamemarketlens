"""Admit the fixed corrected first-pass study on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.corrected_game_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6cg0118"
FULL_SHA256 = "0862781d9fd5f77d9f00984fecdf93b5203b2049ef2bfc38691782b55fa6d4b5"
COMPACT_SHA256 = "b318f3220bfd388ee98a4e68689c4dc6c25ec27151d2721669c8f3bcf505acd9"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Second-game study accounting catalog differs.")
