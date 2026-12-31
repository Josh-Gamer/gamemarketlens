"""SC184. Keep three expired first names and admit one new paired interval."""

from game_market_intel.storage.postgresql import standing_return
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Only the renewed scope can contain a tenth interval."""
    sql = replace_once(
        standing_return.storage(), "IN (4,5,6,7,8,9)", "IN (4,5,6,7,8,9,10)"
    )
    return replace_once(sql, "IN (2,3,4,5,6,7,8,9)", "IN (2,3,4,5,6,7,8,9,10)")


def enable(sql: str) -> str:
    """Count three distinct, matching expired tasks. Preserve every stop and debit."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6,7,8) AND f.singleton",
        "prior.n IN (3,4,5,6,7,8,9) AND f.singleton",
    )
    sql = replace_once(
        sql, "AND (v.cycle NOT IN (6,7) OR (", "AND (v.cycle NOT IN (6,7,9) OR ("
    )
    sql = replace_once(
        sql,
        "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7)",
        "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7,9)",
    )
    return replace_once(
        sql,
        "CASE WHEN prior.n=8 THEN",
        """CASE WHEN prior.n=9 THEN
                 prior.reserved<=interval '900 minutes'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '1000 minutes'
                 AND (SELECT count(*)=3 AND count(DISTINCT t.intent)=1
                      FROM gmi.provider_intervals prev
                      JOIN gmi.provider_tasks t USING(execution_permit)
                      WHERE prev.decision=i.decision AND prev.cycle IN (6,7,9))
              WHEN prior.n=8 THEN""",
    )


def submit(sql: str) -> str:
    """Keep previous rounds intact. Bind the new first name to all three parents."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10))",
    )
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        """IF EXISTS (SELECT FROM gmi.provider_intervals
               WHERE execution_permit=p_scope AND cycle=10) THEN
        IF p_deadline IS NULL OR p_deadline<=clock_timestamp()
                OR p_deadline>a.deadline
        THEN RAISE EXCEPTION 'Task deadline unavailable'; END IF;
        IF next_slot=1 AND (
            SELECT count(*)=3 AND count(DISTINCT prev.cycle)=3
                   AND count(DISTINCT t.parent)=3
                   AND bool_and(t.ordinal=1 AND t.lane='name'
                       AND t.intent=p_intent AND t.parent<>p_parent
                       AND t.supersedes IS NULL AND t.deadline<=a.starts)
            FROM gmi.provider_intervals prev
            JOIN gmi.provider_tasks t USING(execution_permit)
            WHERE prev.decision=p_decision AND prev.cycle IN (6,7,9)) IS NOT TRUE
        THEN RAISE EXCEPTION 'Task history intent differs'; END IF;
    END IF;
    """
        + gate,
    )
