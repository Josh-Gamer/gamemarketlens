"""Frozen Wikidata response security profile; no runtime fingerprint learning."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.wikidata_response_schema import (
    WIKIDATA_SECURITY_CONTRACT as WIKIDATA_SECURITY_CONTRACT,
)

# Task PostgreSQL 18.6: five function bodies and one constraint only; rows unchanged.
WIKIDATA_CATALOG_SHA256 = (
    "ee485d168d030c7610aab79d8d931bd1dc6fdf4b595147d6ed0c4ddf48b64460"
)


def wikidata_catalog_snapshot(connection: Connection) -> object:
    return private_catalog_snapshot(connection)


def admit_wikidata_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(wikidata_catalog_snapshot(connection))
        != WIKIDATA_CATALOG_SHA256
    ):
        raise ValueError("Wikidata response security catalog is incompatible.")
