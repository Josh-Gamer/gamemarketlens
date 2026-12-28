"""SC173. Pin the full and compact catalogs independently of migration input."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import panel_renewal_catalog as prior
from game_market_intel.storage.postgresql.panel_retirement_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pa0204"

# Only check constraints and function bodies change. Reuse the inventory
# queries and cardinalities, never the SC172 fingerprints.
FULL_SHA256 = "dd65db7adac993ecd9f61dd8ff79887056e3bc87f223a49106a26bb78834a2c1"
COMPACT_SHA256 = "a9707ac48fcd4513ad96836d40d346d26ba959fa2dab332f3349f69556743654"
FULL_BYTES = 6496682
COUNTS = prior.COUNTS.copy()
LIMITS = prior.LIMITS
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT
TRIGGER_LIMIT = prior.TRIGGER_LIMIT
COMPACT_SQL = prior.COMPACT_SQL
FUNCTION_NAMES_SQL = prior.FUNCTION_NAMES_SQL
RELATIONS_SQL = prior.RELATIONS_SQL
CATALOG_SQL = prior.CATALOG_SQL
TRIGGERS_SQL = prior.TRIGGERS_SQL
SCHEMA_SQL = prior.SCHEMA_SQL
EXTRA_TYPES_SQL = prior.EXTRA_TYPES_SQL
snapshot = prior.snapshot


def admit_catalog(connection: Connection) -> None:
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Withdrawal catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    admit_catalog(connection)
    digest = definition_digest(
        connection,
        COUNTS,
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=FULL_BYTES,
    )
    if digest != FULL_SHA256:
        raise ValueError("Withdrawal definitions differ.")
