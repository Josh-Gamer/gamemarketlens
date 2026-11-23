"""SC63 catalog for the independently budgeted event review."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v63-event-review-output"
REVISION = "r6eo0094"
OUTPUT_SHA256 = "67ce74cd2625877167730f8de628197bec7220ac00fd77899459ce23722444fa"
OUTPUT_COMPACT_SHA256 = (
    "0a6e07db1835949899b3563a83136b89f93e4b0c0980e2095c8cc9c7e1964af2"
)


def admit_event_review_output_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != OUTPUT_COMPACT_SHA256
    ):
        raise ValueError("Event review output catalog is incompatible.")
