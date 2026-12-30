"""SC177. The two replaced constraints and amended functions keep SC176 counts."""

import re

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import observation_validity_catalog as prior
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_final_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6fz0208"
FULL_SHA256 = "6df1277b82e360676623beb422d42cece7e13f24210e21d1d27cb5348d58e256"
COMPACT_SHA256 = "10ae0bdd651914f3617c3907a88d83b2471f41c694b722408f7d1c2bba632a50"
FULL_BYTES = 6_541_016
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
        raise ValueError("Missing reviewed SC177 measurements.")
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing final catalog differs.")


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
        raise ValueError("Standing final definitions differ.")
