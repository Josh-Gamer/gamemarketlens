"""SC180. Admit one more pair after a single expired, unobserved name task."""

from game_market_intel.storage.postgresql import standing_successor
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """The original three-cycle and unrenewed scopes remain unchanged."""
    ddl = replace_once(standing_successor.storage(), "IN (4,5,6)", "IN (4,5,6,7)")
    return replace_once(ddl, "IN (2,3,4,5,6)", "IN (2,3,4,5,6,7)")


# Retain the prior stop and intake joins. Only the final predecessor can
# have a task. The trusted host independently verifies its exact intent,
# the upstream operation, absence of downstream usage and both ledgers.
_TASKS = """AND (v.cycle<>6 OR (
                         SELECT count(*)=1 AND bool_and(
                             t.ordinal=1 AND t.lane='name' AND t.supersedes IS NULL
                             AND t.submitted BETWEEN k.recorded AND z.recorded
                             AND t.deadline<=least(s.deadline,a.starts)
                             AND t.inserted_xid<>pg_current_xact_id())
                         FROM gmi.provider_tasks t
                         WHERE t.execution_permit=v.execution_permit))
                     AND NOT EXISTS (
                         SELECT FROM gmi.provider_tasks
                         WHERE execution_permit=v.execution_permit AND v.cycle<>6"""


def enable(sql: str) -> str:
    """Keep every earlier time limit and all five downstream exclusions."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5) AND f.singleton",
        "prior.n IN (3,4,5,6) AND f.singleton",
    )
    sql = replace_once(
        sql,
        "AND NOT EXISTS (\n                         SELECT FROM gmi.provider_tasks\n"
        "                         WHERE execution_permit=v.execution_permit",
        _TASKS,
    )
    return replace_once(
        sql,
        "prior.reserved+(a.deadline-a.starts)<=interval '10 hours'",
        """(CASE WHEN prior.n=6 THEN
                 prior.reserved<=interval '10 hours'
                 AND a.deadline-a.starts<=interval '100 minutes'
                 AND prior.reserved+(a.deadline-a.starts)<=interval '700 minutes'
              ELSE prior.reserved+(a.deadline-a.starts)<=interval '10 hours' END)""",
    )


def submit(sql: str) -> str:
    """A fresh first operation must match the expired predecessor's intent."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6))",
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7))",
    )
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        gate
        + """
        AND (next_slot<>1 OR NOT EXISTS (
                SELECT FROM gmi.provider_intervals
                WHERE execution_permit=p_scope AND cycle=7)
             OR EXISTS (
                SELECT FROM gmi.provider_intervals prev
                JOIN gmi.provider_tasks t USING(execution_permit)
                WHERE prev.decision=p_decision AND prev.cycle=6
                  AND t.ordinal=1 AND t.lane='name' AND t.intent=p_intent
                  AND t.parent<>p_parent AND t.deadline<=a.starts))""",
    )
