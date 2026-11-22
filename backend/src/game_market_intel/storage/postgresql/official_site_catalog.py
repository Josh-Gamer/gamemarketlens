"""Exact catalog for official-site discovery from three independent sources."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v60-selected-sites"
REVISION = "r6os0091"
SELECTED_SITES_SHA256 = (
    "0e6dcb310a66b03c9bc9dd376a0584a4ab332c88148d7629de7cf2d832ae1122"
)
SELECTED_SITES_COMPACT_SHA256 = (
    "56b0d0ec22b57db504e3aeae5630e903f21347201978466d3f5a08144e4449fe"
)


def admit_selected_sites_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(web_wait_snapshot(connection, compact=True))
        != SELECTED_SITES_COMPACT_SHA256
    ):
        raise ValueError("Selected official-site catalog is incompatible.")
