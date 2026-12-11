"""Match the measured SC117 catalog without broadening any role."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.blind_editions_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.edition_scope_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6es0148"
FULL_SHA256 = "31d7f93b69ed6dc8feb44beebff28afed0032d3e9b2dac061b77202a43e57df0"
COMPACT_SHA256 = "336438d4e77968b89e26fce51a65dd8cfed216c54c74b277caaf07da373df1c4"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The edition scope catalog differs.")
