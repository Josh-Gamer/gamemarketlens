"""SC187. One separately approved successor to one stopped paired interval.

The immutable decision comes first. Its unique (decision, cycle) is consumed
by the existing interval and intake transaction. The boot-time approval and
scope are still generated and checked independently by the trusted host.
"""

from game_market_intel.storage.postgresql import standing_twelfth
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Install empty as schema owner. Direct, unrenewed enrolment stays at three."""
    ddl = replace_once(
        standing_twelfth.storage(), "cycle IN (4,5,6,7,8,9,10,11,12)", "cycle>=4"
    )
    ddl = replace_once(ddl, "cycle IN (2,3,4,5,6,7,8,9,10,11,12)", "cycle>=2")
    return f"""
{ddl}
CREATE TABLE gmi.provider_successions (
    "authorization" text PRIMARY KEY
        CHECK("authorization" ~ '{PIN}' AND "authorization"<>'{ZERO}'),
    decision text NOT NULL,
    predecessor text NOT NULL UNIQUE REFERENCES gmi.provider_scope_stops,
    cycle integer NOT NULL CHECK(cycle>12),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    first_intent text NOT NULL CHECK(first_intent ~ '{PIN}' AND first_intent<>'{ZERO}'),
    third_intent text NOT NULL CHECK(third_intent ~ '{PIN}' AND third_intent<>'{ZERO}'),
    max_minutes integer NOT NULL CHECK(max_minutes BETWEEN 1 AND cycle::bigint*100),
    not_before timestamptz NOT NULL CHECK(isfinite(not_before)),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at) AND until_at>not_before),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(recorded) AND recorded<until_at),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    UNIQUE(decision,cycle),
    FOREIGN KEY(predecessor,decision)
        REFERENCES gmi.provider_intervals(execution_permit,decision),
    CHECK(first_intent<>third_intent),
    CHECK("authorization" NOT IN (decision,predecessor,first_intent,third_intent))
);
{_protect("provider_successions")}
REVOKE INSERT ON gmi.provider_successions FROM gmi_auth_function_owner;
CREATE POLICY provider_successions_approve ON gmi.provider_successions
    FOR INSERT TO gmi_schema_owner
    WITH CHECK (current_user='gmi_schema_owner' AND session_user<>current_user
                AND inserted_xid=pg_current_xact_id()
                AND pg_try_advisory_xact_lock(18413,15));
"""


# The surrounding SC186 predicate still checks every predecessor, including
# the three expired names and the absence of any later downstream activity.
# A shorter new grant cannot erase time already reserved by a stopped scope.
_SUCCESSION = """
                 a.deadline-a.starts<=interval '100 minutes'
                 AND EXISTS (
                     SELECT FROM gmi.provider_successions g
                     JOIN gmi.provider_intervals v ON v.execution_permit=g.predecessor
                     JOIN gmi.provider_scope_stops z USING(execution_permit)
                     WHERE g.decision=i.decision AND g.owner_id=a.owner_id
                       AND g.cycle=prior.n+1 AND v.cycle=prior.n
                       AND v.decision=i.decision AND v.followon=f.evidence
                       AND z.recorded<=g.recorded AND g.recorded<=a.starts
                       AND g.inserted_xid<>pg_current_xact_id()
                       AND g."authorization" NOT IN (p_approval,p_scope,p_supplement)
                       AND g.not_before<=a.starts AND a.deadline<=g.until_at
                       AND prior.reserved+(a.deadline-a.starts)
                           <=make_interval(mins=>g.max_minutes)
                       AND (SELECT count(*)=3 AND bool_and(t.intent=g.first_intent)
                            FROM gmi.provider_intervals prev
                            JOIN gmi.provider_tasks t USING(execution_permit)
                            WHERE prev.decision=i.decision AND prev.cycle IN (6,7,9)))
"""


def enable(sql: str) -> str:
    """Keep historical limits and the final live clock and withdrawal checks."""
    sql = replace_once(
        sql,
        "prior.n IN (3,4,5,6,7,8,9,10,11) AND f.singleton",
        "prior.n>=3 AND f.singleton",
    )
    return replace_once(
        sql,
        "CASE WHEN prior.n=11 THEN",
        "CASE WHEN prior.n>=12 THEN"
        + _SUCCESSION
        + "              WHEN prior.n=11 THEN",
    )


def submit(sql: str) -> str:
    """Preserve slot order and fresh parents. Bind both approved search intents."""
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (4,5,6,7,8,9,10,11,12))",
        "WHERE execution_permit=p_scope AND cycle>=4)",
    )
    sql = replace_once(
        sql,
        "WHERE execution_permit=p_scope AND cycle IN (10,11,12)) THEN",
        "WHERE execution_permit=p_scope AND cycle>=10) THEN",
    )
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        gate
        + """
        AND (next_slot NOT IN (1,3) OR EXISTS (
            SELECT FROM gmi.provider_intervals i
            LEFT JOIN gmi.provider_successions g USING(decision,cycle)
            WHERE i.execution_permit=p_scope AND i.decision=p_decision
              AND (i.cycle<=12 OR (g.owner_id=p_owner AND p_intent=CASE
                   WHEN next_slot=1 THEN g.first_intent ELSE g.third_intent END))))""",
    )
