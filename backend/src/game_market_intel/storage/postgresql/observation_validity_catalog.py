"""SC176. Same bounded inventory as SC175, separately pinned definitions."""

import re

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import review_preparation_catalog as prior
from game_market_intel.storage.postgresql.observation_validity_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6ov0207"
FULL_SHA256 = "1d61d7f04a0533bca214912ccff70817a2148af1b9e1779322d756ac9d25bcc2"
COMPACT_SHA256 = "1ec7a88c82b4b5bae29c63b5673639f24cbdf7ef9586b3c0effa33ad6203ce0a"
FULL_BYTES = 6_538_521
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
        raise ValueError("Missing reviewed SC176 measurements.")
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Observation validity catalog differs.")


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
        raise ValueError("Observation validity definitions differ.")
