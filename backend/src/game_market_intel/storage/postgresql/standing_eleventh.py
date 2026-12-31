"""SC185. Extend only the reviewed follow-on by one interval after an empty tenth."""

from game_market_intel.storage.postgresql import standing_tenth
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    sql = replace_once(
        standing_tenth.storage(), "IN (4,5,6,7,8,9,10)", "IN (4,5,6,7,8,9,10,11)"
    )
    return replace_once(sql, "IN (2,3,4,5,6,7,8,9,10)", "IN (2,3,4,5,6,7,8,9,10,11)")


def enable(sql: str) -> str:
    """The existing no-activity predicate applies to ten, never exempt it."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6,7,8,9) AND f.singleton",
        "prior.n IN (3,4,5,6,7,8,9,10) AND f.singleton",
    )
    return replace_once(
        sql,
        "CASE WHEN prior.n=9 THEN",
        """CASE WHEN prior.n=10 THEN
                 prior.reserved<=interval '1000 minutes'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '1100 minutes'
                 AND (SELECT count(*)=3 AND count(DISTINCT t.intent)=1
                      FROM gmi.provider_intervals prev
                      JOIN gmi.provider_tasks t USING(execution_permit)
                      WHERE prev.decision=i.decision AND prev.cycle IN (6,7,9))
              WHEN prior.n=9 THEN""",
    )


def submit(sql: str) -> str:
    """Use the original three distinct, expired, unobserved first-name tasks."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11))",
    )
    return replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle=10) THEN",
        "WHERE execution_permit=p_scope AND cycle IN (10,11)) THEN",
    )
