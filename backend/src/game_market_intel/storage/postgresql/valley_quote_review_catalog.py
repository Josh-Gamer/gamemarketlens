"""SC101 accounting catalog with the same objects and ACLs as SC100."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6vq0132"
FULL_SHA256 = "18a9cf5d5ffa734c99d801937a794ef4451a2b3fe5b6bc16701f0b468394de3f"
COMPACT_SHA256 = "6931185a16b0a8c9667a5d7d49a1f566eafefa3ea0d385fb3043afd1e3b9a561"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The three-comment accounting catalog differs.")
