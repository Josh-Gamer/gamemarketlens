"""SC181. One fresh paired intake after two expired, unobserved names."""

from game_market_intel.storage.postgresql import standing_resume
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Only an existing follow-on can use the eighth interval."""
    ddl = replace_once(standing_resume.storage(), "IN (4,5,6,7)", "IN (4,5,6,7,8)")
    return replace_once(ddl, "IN (2,3,4,5,6,7)", "IN (2,3,4,5,6,7,8)")


def enable(sql: str) -> str:
    """Keep empty cycles 2–5, require one expired name each in 6 and 7."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6) AND f.singleton",
        "prior.n IN (3,4,5,6,7) AND f.singleton",
    )
    prior = standing_resume._TASKS
    sql = replace_once(sql, prior, prior.replace("v.cycle<>6", "v.cycle NOT IN (6,7)"))
    return replace_once(
        sql,
        "CASE WHEN prior.n=6 THEN",
        """CASE WHEN prior.n=7 THEN
                 prior.reserved<=interval '700 minutes'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '800 minutes'
              WHEN prior.n=6 THEN""",
    )


def submit(sql: str) -> str:
    """Match the first name to both stopped operations without reusing either."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8))",
    )
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        gate
        + """
        AND (next_slot<>1 OR NOT EXISTS (
                SELECT FROM gmi.provider_intervals
                WHERE execution_permit=p_scope AND cycle=8)
             OR (SELECT count(*)=2 AND count(DISTINCT prev.cycle)=2
                        AND count(DISTINCT t.parent)=2
                        AND bool_and(t.ordinal=1 AND t.lane='name'
                            AND t.intent=p_intent AND t.parent<>p_parent
                            AND t.supersedes IS NULL AND t.deadline<=a.starts)
                 FROM gmi.provider_intervals prev
                 JOIN gmi.provider_tasks t USING(execution_permit)
                 WHERE prev.decision=p_decision AND prev.cycle IN (6,7)))""",
    )
