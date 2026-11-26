"""Catalog for the official-site guard with the same objects and grants as SC77."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.formal_price_refresh_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.site_claim_upgrade import CONTRACT as CONTRACT

REVISION = "r6ob0109"
COMPACT_SHA256 = "82eea2edd52c8bdb2eb6332d627ea66998c38c1f8dba7e93057f1bef43582721"
FULL_SHA256 = "04d47cc275db0801306a204ad98703b47c405aa127077e573be3700e87d76a4a"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Official-site claim catalog differs.")
