"""SC186. One further paired interval after the empty eleventh interval."""

from game_market_intel.storage.postgresql import standing_eleventh
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    sql = replace_once(
        standing_eleventh.storage(),
        "IN (4,5,6,7,8,9,10,11)",
        "IN (4,5,6,7,8,9,10,11,12)",
    )
    return replace_once(
        sql, "IN (2,3,4,5,6,7,8,9,10,11)", "IN (2,3,4,5,6,7,8,9,10,11,12)"
    )


def enable(sql: str) -> str:
    """Only six, seven and nine may retain one expired first task each."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6,7,8,9,10) AND f.singleton",
        "prior.n IN (3,4,5,6,7,8,9,10,11) AND f.singleton",
    )
    return replace_once(
        sql,
        "CASE WHEN prior.n=10 THEN",
        """CASE WHEN prior.n=11 THEN
                 prior.reserved<=interval '1100 minutes'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '1200 minutes'
                 AND (SELECT count(*)=3 AND count(DISTINCT t.intent)=1
                      FROM gmi.provider_intervals prev
                      JOIN gmi.provider_tasks t USING(execution_permit)
                      WHERE prev.decision=i.decision AND prev.cycle IN (6,7,9))
              WHEN prior.n=10 THEN""",
    )


def submit(sql: str) -> str:
    """Bind the new first task to all three expired names and distinct parents."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11,12))",
    )
    return replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (10,11)) THEN",
        "WHERE execution_permit=p_scope AND cycle IN (10,11,12)) THEN",
    )
