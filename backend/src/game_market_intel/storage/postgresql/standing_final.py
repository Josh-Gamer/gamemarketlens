"""SC177. One final paired intake on the existing singleton continuation.

The original fence, cumulative time, supply counters and decision stop all
remain in force. Target eligibility and independent receiver identity stay
with the authenticated client and the trusted scheduler, not in the schema.
"""

from game_market_intel.storage.postgresql import standing_followon
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Keep the direct enrollment path and every unrenewed decision at three."""
    return f"""
ALTER TABLE gmi.provider_intervals
    ADD CONSTRAINT provider_cycle_probe CHECK (cycle BETWEEN 1 AND 3) NOT VALID;
DO $cycle$
DECLARE prior_name name;
BEGIN
    SELECT p.conname INTO STRICT prior_name
    FROM pg_catalog.pg_constraint p
    JOIN pg_catalog.pg_constraint probe ON probe.conrelid=p.conrelid
      AND probe.conname='provider_cycle_probe' AND probe.contype='c'
    WHERE p.conrelid='gmi.provider_intervals'::regclass
      AND p.contype='c' AND p.convalidated AND p.conislocal AND p.oid<>probe.oid
      AND pg_catalog.pg_get_expr(p.conbin,p.conrelid)
          =pg_catalog.pg_get_expr(probe.conbin,probe.conrelid);
    EXECUTE 'ALTER TABLE gmi.provider_intervals DROP CONSTRAINT '
        || pg_catalog.quote_ident(prior_name);
END
$cycle$;
ALTER TABLE gmi.provider_intervals
    DROP CONSTRAINT provider_cycle_probe,
    DROP CONSTRAINT provider_interval_clock,
    ADD CONSTRAINT provider_interval_cycle CHECK (
        cycle BETWEEN 1 AND 3 OR (cycle=4 AND followon IS NOT NULL)),
    ADD CONSTRAINT provider_interval_clock CHECK (
        (followon IS NULL AND {standing_followon._ORIGINAL})
        OR (followon IS NOT NULL AND cycle IN (2,3,4) AND isfinite(ends)
            AND ends-interval '336 hours'>sealed
            AND ends-interval '336 hours'<=accepted+interval '336 hours'
            AND ends-interval '336 hours'<=sealed+interval '168 hours'));
"""


# SC174's prior.closed already checks the original owner, application, actor,
# incident, remainder, predecessor stops, clock and supplement on every row.
# Count both required approvals positively, including the stop-before-rebind
# boundary. A missing intake must not look like an unused one.
_FINAL = """
          (prior.n IN (1,2) OR (
              prior.n=3 AND f.singleton AND f.first_cycle=2 AND r.profiles=2
              AND a.purpose='product:name,profile'
              AND a.period_seconds=600 AND a.turns=4
              AND (SELECT count(*)=2
                   FROM gmi.provider_intervals v
                   JOIN gmi.provider_scopes s USING(execution_permit)
                   JOIN gmi.provider_intakes k USING(execution_permit)
                   JOIN gmi.provider_scope_stops z USING(execution_permit)
                   WHERE v.decision=i.decision AND v.cycle IN (2,3)
                     AND v.followon=f.evidence AND v.ends=f.until_at
                     AND k.supplement=r.proof AND k.approval<>p_approval
                     AND k.inserted_xid<>pg_current_xact_id()
                     AND z.xmin<>pg_current_xact_id()::xid AND z.actor=i.actor
                     AND s.starts<=k.recorded AND k.recorded<=z.recorded
                     AND (v.cycle=3 OR z.recorded<=(
                         SELECT t.starts FROM gmi.provider_intervals u
                         JOIN gmi.provider_scopes t USING(execution_permit)
                         WHERE u.decision=i.decision AND u.cycle=3))
                     AND (s.purpose,s.period_seconds,s.turns)
                         =(a.purpose,a.period_seconds,a.turns)
                     AND NOT EXISTS (
                         SELECT FROM gmi.provider_tasks
                         WHERE execution_permit=v.execution_permit
                         UNION ALL SELECT FROM gmi.provider_observations
                         WHERE execution_permit=v.execution_permit
                         UNION ALL SELECT FROM gmi.provider_draws
                         WHERE execution_permit=v.execution_permit
                         UNION ALL SELECT FROM gmi.provider_presentations
                         WHERE execution_permit=v.execution_permit
                         UNION ALL SELECT FROM gmi.provider_deliveries
                         WHERE execution_permit=v.execution_permit
                         UNION ALL SELECT FROM gmi.provider_confirmations
                         JOIN gmi.provider_presentations USING(challenge)
                         WHERE execution_permit=v.execution_permit))))
"""


def enable(sql: str) -> str:
    """Only the authenticated intake may append this fourth interval."""
    return replace_once(sql, "prior.n IN (1,2)", _FINAL.strip())


def submit(sql: str) -> str:
    """Keep the original pending, supersession and charging rules on each slot."""
    gate = "IF (p_deadline<=a.deadline AND next_slot<=a.turns"
    return replace_once(
        sql,
        gate,
        gate
        + """
        AND (NOT EXISTS (SELECT FROM gmi.provider_intervals
                         WHERE execution_permit=p_scope AND cycle=4)
             OR p_lane=(ARRAY['name','profile','name','profile'])[next_slot])""",
    )
