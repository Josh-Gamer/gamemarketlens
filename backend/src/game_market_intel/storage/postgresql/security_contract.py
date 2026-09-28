"""Independent, frozen security profiles; Alembic remains the physical revision."""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
)

SECURITY_CONTRACT = "gml-security-v1"
SECURITY_FUNCTION = "security_contract_version"
SECURITY_CATALOG_SHA256 = (
    "95ae87e2b713ba8a48d891b3a12be3204e2815f24c76af22f714077dc5a84b2d"
)
SECURITY_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(32, 306, 522, 81, 96, 59)._asdict()
)
MARKER_PRESENT_SQL = (
    "SELECT to_regprocedure('gmi.security_contract_version()') IS NOT NULL"
)
LEGACY_PROFILES = frozenset(
    {
        "g17aj0013",
        "g18m0014",
        "r4ad0015",
        "r4it0016",
        "r5ps0017",
        "r1lm0018",
        "r4oc0019",
        "r4jg0020",
        "r5su0021",
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
    }
)


def security_profile(connection: Connection, revision: object) -> str:
    """Select a candidate only; callers must enforce its complete fingerprint."""
    if isinstance(revision, str) and revision in LEGACY_PROFILES:
        return revision
    if (
        not isinstance(revision, str)
        or re.fullmatch(r"[a-zA-Z0-9_]{1,32}", revision) is None
        or connection.execute(text(MARKER_PRESENT_SQL)).scalar_one() is not True
    ):
        raise ValueError("Security contract is unavailable.")
    return SECURITY_CONTRACT


def latest_security_profile(connection: Connection) -> str:
    """Receiver/checker metadata selection, without granting version execution."""
    present = connection.execute(text(MARKER_PRESENT_SQL)).scalar_one()
    if type(present) is not bool:
        raise ValueError("Security contract metadata unavailable.")
    return SECURITY_CONTRACT if present else "r5na0027"
