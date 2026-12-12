"""Check the catalog for a single bound correction of a verified edition."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.reading_continuation_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.verified_reading_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6vr0154"
FULL_SHA256 = "eff69d73c8238ed6693749559bbc954138099526241a73fbebc63e0a077ad744"
COMPACT_SHA256 = "8192e700907926424b15cb60ac61ae7e673373bc8f283974410945a026d8890b"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The verified reading catalog differs.")
