"""SC163. Independent grouped measurement of the combined panel catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import independent_panel_catalog as prior
from game_market_intel.storage.postgresql.combined_panel_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CATALOG_SQL = prior.CATALOG_SQL
COMPACT_SQL = prior.COMPACT_SQL
EXTRA_TYPES_SQL = prior.EXTRA_TYPES_SQL
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
FUNCTION_NAMES_SQL = prior.FUNCTION_NAMES_SQL
LIMITS = prior.LIMITS
RELATION_LIMIT = prior.RELATION_LIMIT
RELATIONS_SQL = prior.RELATIONS_SQL
SCHEMA_SQL = prior.SCHEMA_SQL
TRIGGER_LIMIT = prior.TRIGGER_LIMIT
TRIGGERS_SQL = prior.TRIGGERS_SQL
snapshot = prior.snapshot
REVISION = "r6cp0194"

# r6cp0194 / gml-security-v163-combined-panel
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "a016754f9c4c27adb26e963fc66443e3948f3c2a7641c8bb5979fcf3461577eb",
    "26433f46062869a23cf53b019504595cfc1f4589f71e28c12ab1afdcd8d38ce5",
    6_199_288,
    {
        "tables": 219,
        "columns": 1977,
        "indexes": 514,
        "policies": 387,
        "functions": 652,
        "constraints": 3828,
    },
)


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Combined panel catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Combined panel catalog differs.")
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
        raise ValueError("Combined panel definitions differ.")
