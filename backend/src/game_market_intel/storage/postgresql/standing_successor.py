"""SC179. Allow one more ordered pair of searches and profiles after four stops."""

from game_market_intel.storage.postgresql import standing_continuation
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Extend the two SC178 constraints on the original follow-on only."""
    ddl = replace_once(standing_continuation.storage(), "IN (4,5)", "IN (4,5,6)")
    return replace_once(ddl, "IN (2,3,4,5)", "IN (2,3,4,5,6)")


def enable(sql: str) -> str:
    """Preserve the count, linkage, empty ledgers and ordered stop checks."""
    return replace_once(
        sql,
        "prior.n IN (3,4) AND f.singleton",
        "prior.n IN (3,4,5) AND f.singleton",
    )


def submit(sql: str) -> str:
    """Check the actual next name/profile slot in all three paired rounds."""
    return replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6))",
    )
