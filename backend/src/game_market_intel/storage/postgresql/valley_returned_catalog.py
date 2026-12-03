"""SC102 admission for the returned Steam translations."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.valley_quote_review_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.valley_returned_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6vr0133"
FULL_SHA256 = "5c50b83afc1bcd39c999c61f94f2cdc8920c76525f546a26d6c78042aa54393d"
COMPACT_SHA256 = "58807c4077a186987b392887020ce9ea0e868274ebd07fde95aa4e63483cbae0"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The returned-reading catalog differs.")
