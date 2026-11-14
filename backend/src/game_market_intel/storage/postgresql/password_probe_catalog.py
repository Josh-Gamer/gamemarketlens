"""SC56 non-authorizing password freshness reads; no business guard change."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v56-password-probe"
REVISION = "r6pr0087"
# Freeze from restricted isolated migration and full/compact independent parity.
PASSWORD_PROBE_SHA256 = (
    "e33fbf9421102de1bb3b9bfb3c3fbcee32d7f916ff1ddb5429465304f1ae1563"
)
PASSWORD_PROBE_COMPACT_SHA256 = (
    "c4933e938a672465fa491f2b72b697790ef86477d010216e4fb00febd9958f7e"
)


def admit_password_probe_catalog(connection: Connection) -> None:
    if (
        not PASSWORD_PROBE_COMPACT_SHA256
        or catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != PASSWORD_PROBE_COMPACT_SHA256
    ):
        raise ValueError("Password probe catalog is incompatible.")
