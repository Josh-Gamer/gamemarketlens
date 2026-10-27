"""SC44 metadata projection; relation inventories remain exactly SC43's."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    news_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

freshness_snapshot = news_snapshot
CONTRACT = "gml-security-v44-administration-freshness"
REVISION = "r6af0075"
# Frozen by the restricted PostgreSQL 18.6 component and rollback proof.
FRESHNESS_SHA256 = "befa03da9c65c7c5ab3a9388c2a7b8fd21e3d57ce3d37d0b51c2533239ca3890"
FRESHNESS_COMPACT_SHA256 = (
    "41d2e48ca053c1130624689c357c2efdf0572ab353c215db2a99f04353d64000"
)


def admit_freshness_catalog(connection: Connection) -> None:
    if (
        not FRESHNESS_COMPACT_SHA256
        or catalog_fingerprint(freshness_snapshot(connection, compact=True))
        != FRESHNESS_COMPACT_SHA256
    ):
        raise ValueError("Administration freshness catalog is incompatible.")
