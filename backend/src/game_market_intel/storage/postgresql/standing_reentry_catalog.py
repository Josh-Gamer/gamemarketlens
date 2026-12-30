"""SC181. Check the full and compact definitions of the reentry route."""

import re

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_resume_catalog as prior
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_reentry_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6re0212"
FULL_SHA256 = "7759e50c9c0806158b3f01e6330d3e08d04e756fb56ba8eabe644decfde7a37b"
COMPACT_SHA256 = "f4493bc96ad0915cf87ada8eb5ee3f66413fa9454eb6f520fee0d39e754dcdfd"
FULL_BYTES = 6543401
COUNTS = prior.COUNTS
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
    if (
        FULL_BYTES <= 0
        or FULL_SHA256 == COMPACT_SHA256
        or any(
            not re.fullmatch(r"[a-f0-9]{64}", value) or value == "0" * 64
            for value in (FULL_SHA256, COMPACT_SHA256)
        )
    ):
        raise ValueError("Missing reviewed SC181 measurements.")
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing reentry catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    admit_catalog(connection)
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
        raise ValueError("Standing reentry definitions differ.")
