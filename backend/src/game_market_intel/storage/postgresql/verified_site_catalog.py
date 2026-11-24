"""Catalog for verified same-host HTTPS counterparts of selected-game declarations."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_stage_recovery_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v70-verified-official-sites"
REVISION = "r6vo0101"
FULL_SHA256 = "dfb2df7750e5807dbc747b57301915f2fdd61b353c0687230524f47d5929b6a2"
COMPACT_SHA256 = "ba65dd16d9a05b5cd98ca4c4b1ab5252b161e518fddc628cdf222ec54a62a9c1"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Verified official-site catalog is incompatible.")
