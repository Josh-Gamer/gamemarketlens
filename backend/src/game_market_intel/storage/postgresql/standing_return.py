"""SC182. Admit the ninth interval after an empty, stopped eighth."""

from game_market_intel.storage.postgresql import standing_reentry
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Keep the original and renewed interval shapes distinct."""
    ddl = replace_once(standing_reentry.storage(), "IN (4,5,6,7,8)", "IN (4,5,6,7,8,9)")
    return replace_once(ddl, "IN (2,3,4,5,6,7,8)", "IN (2,3,4,5,6,7,8,9)")


def enable(sql: str) -> str:
    """Preserve the stop proofs and the exclusive task exception for six and seven."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6,7) AND f.singleton",
        "prior.n IN (3,4,5,6,7,8) AND f.singleton",
    )
    return replace_once(
        sql,
        "CASE WHEN prior.n=7 THEN",
        """CASE WHEN prior.n=8 THEN
                 prior.reserved<=interval '800 minutes'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '900 minutes'
              WHEN prior.n=7 THEN""",
    )


def submit(sql: str) -> str:
    """A new parent must still match both expired, unobserved English searches."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9))",
    )
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle=8)",
        "WHERE execution_permit=p_scope AND cycle IN (8,9))",
    )
    # Only classify after the session and scope checks. Preserve all existing
    # predicates, including the exact pair count and the fresh parent check.
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        """IF EXISTS (SELECT FROM gmi.provider_intervals
               WHERE execution_permit=p_scope AND cycle=9) THEN
        IF p_deadline IS NULL OR p_deadline<=clock_timestamp()
                OR p_deadline>a.deadline
        THEN RAISE EXCEPTION 'Task deadline unavailable'; END IF;
        IF next_slot=1 AND EXISTS (
            SELECT FROM gmi.provider_intervals prev
            JOIN gmi.provider_tasks t USING(execution_permit)
            WHERE prev.decision=p_decision AND prev.cycle IN (6,7)
              AND t.intent IS DISTINCT FROM p_intent)
        THEN RAISE EXCEPTION 'Task history intent differs'; END IF;
    END IF;
    """
        + gate,
    )
