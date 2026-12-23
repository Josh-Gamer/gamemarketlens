"""SC151. Pin source lease definitions without widening SC150 bounds."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import lookup_retry_catalog as prior
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.source_lease_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sl0182"

# r6sl0182 / gml-security-v151-source-lease
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "8685c44cfeaf744dac48df9c48525cc1b1d39c479e3e072ad50e73aa6df6e2ef",
    "10bdf267b7b0e25c85c760c455d5e9f7bcdc12f5f7cf491eb1968c9a2d35cd44",
    5_689_976,
    {
        "tables": 211,
        "columns": 1887,
        "indexes": 494,
        "policies": 378,
        "functions": 634,
        "constraints": 3645,
    },
)

# Only function bodies change. Reuse the exact bounded inventory.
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
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Source lease catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Source lease catalog differs.")
    actual = definition_digest(
        connection,
        COUNTS,
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=FULL_BYTES,
    )
    if actual != FULL_SHA256:
        raise ValueError("Source lease definitions differ.")
