"""SC178. Permit a fifth paired intake only after three stopped empty scopes."""

from game_market_intel.storage.postgresql import standing_final, standing_followon
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Only the existing singleton follow-on may use the two later cycles."""
    return f"""
ALTER TABLE gmi.provider_intervals
    DROP CONSTRAINT provider_interval_cycle,
    DROP CONSTRAINT provider_interval_clock,
    ADD CONSTRAINT provider_interval_cycle CHECK (
        cycle BETWEEN 1 AND 3 OR (cycle IN (4,5) AND followon IS NOT NULL)),
    ADD CONSTRAINT provider_interval_clock CHECK (
        (followon IS NULL AND {standing_followon._ORIGINAL})
        OR (followon IS NOT NULL AND cycle IN (2,3,4,5) AND isfinite(ends)
            AND ends-interval '336 hours'>sealed
            AND ends-interval '336 hours'<=accepted+interval '336 hours'
            AND ends-interval '336 hours'<=sealed+interval '168 hours'));
"""


def enable(sql: str) -> str:
    """Count every required stopped intake and check consecutive stop times."""
    # The predecessor enforces unique (decision, cycle), the same owner,
    # purpose, supplement and clock, six empty ledgers and the final stop.
    # Preserve all of those predicates for both paired continuations.
    previous = standing_final._FINAL.strip()
    condition = previous
    for old, new in (
        ("prior.n=3", "prior.n IN (3,4)"),
        ("count(*)=2", "count(*)=prior.n-1"),
        ("v.cycle IN (2,3)", "v.cycle BETWEEN 2 AND prior.n"),
        ("v.cycle=3 OR", "v.cycle=prior.n OR"),
        ("u.cycle=3", "u.cycle=v.cycle+1"),
    ):
        condition = replace_once(condition, old, new)
    return replace_once(sql, previous, condition)


def submit(sql: str) -> str:
    """Require the same strict name/profile ordering in both paired cycles."""
    return replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle=4)",
        "WHERE execution_permit=p_scope AND cycle IN (4,5))",
    )
