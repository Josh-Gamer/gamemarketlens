"""Admit the scoped Simplified Chinese four-item repair."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_simplified_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6sf0125"
FULL_SHA256 = "41c7b92cef4ab179d197321b409fa011bfb2bab47bf95af0a35cabd5249e8724"
COMPACT_SHA256 = "60ec75d6f1454265bb772addc3436bcd6eecf249b8caa37aa1c7928c9824ce91"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
