"""Frozen successor for image configuration reads; all SC11 data is preserved."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_language_catalog import (
    language_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

VISUAL_READ_SECURITY_CONTRACT = "gml-security-v12-visual-read"
# Reviewed PostgreSQL 18.6: five function bodies only; no table, ACL or data change.
VISUAL_READ_CATALOG_SHA256 = (
    "6a5cfadea7d7ffbde1c09c4821f2c0c50b08055207d666b206832f3c31fba5de"
)


def admit_visual_read_catalog(connection: Connection) -> None:
    if (
        not VISUAL_READ_CATALOG_SHA256
        or catalog_fingerprint(language_catalog_snapshot(connection))
        != VISUAL_READ_CATALOG_SHA256
    ):
        raise ValueError("Visual-read security catalog is incompatible.")
