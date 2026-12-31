"""SC188. Retain stopped name tasks without granting a new operation."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Seventeen is a historical fact, not an execution limit. Each subsequent
# interval has its own immutable authorization and may have stopped empty.
# Count intervals, not tasks. The schema guarantees one grant, intake and
# stop per interval. Never let two tasks compensate for a missing interval.
_HISTORY = """(g.cycle<=17 OR (
    SELECT count(*)=g.cycle-17
    FROM gmi.provider_intervals h
    JOIN gmi.provider_scopes s USING(execution_permit)
    JOIN gmi.provider_intakes k USING(execution_permit)
    JOIN gmi.provider_scope_stops z USING(execution_permit)
    JOIN gmi.provider_successions approved ON approved.decision=h.decision
        AND approved.cycle=h.cycle
    JOIN gmi.provider_intervals predecessor
        ON predecessor.execution_permit=approved.predecessor
        AND predecessor.decision=h.decision AND predecessor.cycle=h.cycle-1
    JOIN gmi.provider_scope_stops stopped
        ON stopped.execution_permit=predecessor.execution_permit
    WHERE h.decision=g.decision AND h.cycle>=17 AND h.cycle<g.cycle
      AND approved.owner_id=g.owner_id AND s.owner_id=g.owner_id
      AND stopped.recorded<=approved.recorded AND approved.recorded<=s.starts
      AND approved.not_before<=s.starts AND s.deadline<=approved.until_at
      AND approved.inserted_xid<>pg_current_xact_id()
      AND s.starts<=k.recorded AND k.recorded<=z.recorded AND z.recorded<=a.starts
      AND (SELECT (h.cycle>17 AND count(*)=0)
              OR (count(*)=1 AND count(*) FILTER (WHERE
                   t.ordinal=1 AND t.lane='name' AND t.supersedes IS NULL
                   AND t.intent=approved.first_intent AND t.intent=g.first_intent
                   AND t.submitted BETWEEN k.recorded AND z.recorded
                   AND t.deadline<=s.deadline AND t.deadline<=z.recorded
                   AND t.inserted_xid<>pg_current_xact_id()
                   AND NOT EXISTS (SELECT 1 FROM gmi.provider_tasks u
                                   WHERE u.supersedes=t.parent))=1)
           FROM gmi.provider_tasks t WHERE t.execution_permit=h.execution_permit)))"""


def enable(sql: str) -> str:
    """Keep the three old exceptions and all five downstream exclusions."""
    # Only move task checks for the new history into the grant-bound predicate.
    # The stop, scope, rollover and downstream predicates still cover every row.
    sql = replace_once(
        sql,
        "execution_permit=v.execution_permit AND v.cycle NOT IN (6,7,9)",
        "execution_permit=v.execution_permit AND v.cycle<17 AND v.cycle NOT IN (6,7,9)",
    )
    return replace_once(
        sql,
        "g.cycle=prior.n+1 AND v.cycle=prior.n",
        f"g.cycle=prior.n+1 AND {_HISTORY} AND v.cycle=prior.n",
    )


# No replacement within a new interval. The predecessor parent remains
# permanently bound even when the intent of a fresh operation is identical.
_FRESH = """(NOT EXISTS (SELECT 1 FROM gmi.provider_intervals
                WHERE execution_permit=p_scope AND cycle>17)
             OR (prior_parent IS NULL AND NOT EXISTS (
                 SELECT 1 FROM gmi.provider_tasks WHERE parent=p_parent)))"""


def submit(sql: str) -> str:
    """Recheck the stopped history against the first authorized search."""
    sql = replace_once(
        sql,
        "p_deadline<=a.deadline AND next_slot<=a.turns",
        f"p_deadline<=a.deadline AND {_FRESH} AND next_slot<=a.turns",
    )
    return replace_once(
        sql,
        "g.owner_id=p_owner AND p_intent=CASE",
        f"g.owner_id=p_owner AND (next_slot<>1 OR {_HISTORY}) AND p_intent=CASE",
    )
