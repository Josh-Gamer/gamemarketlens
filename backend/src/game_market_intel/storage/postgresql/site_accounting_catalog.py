"""Frozen catalog for accounting replay of the selected official-site policy."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v61-site-accounting"
REVISION = "r6oa0092"
ACCOUNTING_SHA256 = "561e13fc4abdeabd2d8ca0e43a63c788dc7ab94439242323ce1bf63c009c405c"
ACCOUNTING_COMPACT_SHA256 = (
    "492c4e21b846c3022b62d4a4eeedf405f1cb89f235ad8cbfbcf79f438469324c"
)


def admit_site_accounting_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != ACCOUNTING_COMPACT_SHA256
    ):
        raise ValueError("Official-site accounting catalog is incompatible.")
