"""Pinned catalog for the SC58 fee recovery successor."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v58-model-followup"
REVISION = "r4mf0089"
FOLLOWUP_SHA256 = "4185d774eee13e8c5699c78c0173fecb9b8507880eb297be9b4314c40462424c"
FOLLOWUP_COMPACT_SHA256 = (
    "ba5b640456ca6b7aa864f234732bc145e5783eb8d4e695cba13fd87617b4ce0c"
)


def admit_followup_catalog(connection: Connection) -> None:
    observed = web_wait_snapshot(connection, compact=True)
    if catalog_fingerprint(observed) != FOLLOWUP_COMPACT_SHA256:
        raise ValueError("Model follow-up catalog is incompatible.")
