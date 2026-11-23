"""SC65 catalog for shared-budget admission of a saved event review."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import snapshot

CONTRACT = "gml-security-v65-saved-review-budget"
REVISION = "r6sb0096"
FULL_SHA256 = "00c5be96a22637518cc0ea4cc48fbb76dc63800055f106faac932d25b87f61e2"
COMPACT_SHA256 = "42d40a5c9a05e7730b2b15e601d851fe40f4af221599dedd9ab091b0c2297bb9"


def admit_saved_review_budget_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Saved review budget catalog is incompatible.")
