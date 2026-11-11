"""SC51 saved-news recovery; unchanged objects, privileges and retained data."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v51-news-recovery"
REVISION = "r6nr0082"
# Freeze after restricted isolated installation and independent readback.
RECOVERY_SHA256 = "66be2a15b8f93dc6fbe5c0a614ec24206c71de085107f4664bd409fa596954eb"
RECOVERY_COMPACT_SHA256 = (
    "4a5f29bdeacb79f79f85409d96d352977a11c37751e73d761804c40ab4febbae"
)


def admit_news_recovery_catalog(connection: Connection) -> None:
    if (
        not RECOVERY_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != RECOVERY_COMPACT_SHA256
    ):
        raise ValueError("Saved-news recovery catalog is incompatible.")
