"""SC174. Add one time-only continuation of the original standing decision.

Run storage as schema owner after authenticating the predecessor catalog and
taking the existing control locks. A separately reviewed migration appends
the single row under a transient column grant. No scope is created here.
"""

from game_market_intel.storage.postgresql import standing_extension
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Match the actual parsed expression in this database. Do not guess the
# generated constraint name or drop a different CHECK on the same columns.
_ORIGINAL = """isfinite(ends) AND ends>sealed
        AND ends<=accepted+interval '336 hours' AND ends<=sealed+interval '168 hours'"""


def storage() -> str:
    """Only a later cycle with the matching decision and exact end can opt in."""
    return f"""
ALTER TABLE gmi.provider_renewals
    ADD CONSTRAINT provider_original_clock UNIQUE(original,evidence,until_at);
ALTER TABLE gmi.provider_intervals
    ADD CONSTRAINT provider_original_authority UNIQUE(execution_permit,decision),
    ADD CONSTRAINT provider_clock_probe CHECK ({_ORIGINAL}) NOT VALID;
DO $clock$
DECLARE prior_name name;
BEGIN
    SELECT p.conname INTO STRICT prior_name
    FROM pg_catalog.pg_constraint p
    JOIN pg_catalog.pg_constraint probe ON probe.conrelid=p.conrelid
      AND probe.conname='provider_clock_probe' AND probe.contype='c'
    WHERE p.conrelid='gmi.provider_intervals'::regclass
      AND p.contype='c' AND p.convalidated AND p.conislocal AND p.oid<>probe.oid
      AND pg_catalog.pg_get_expr(p.conbin,p.conrelid)
          =pg_catalog.pg_get_expr(probe.conbin,probe.conrelid);
    EXECUTE 'ALTER TABLE gmi.provider_intervals DROP CONSTRAINT '
        || pg_catalog.quote_ident(prior_name);
END
$clock$;

CREATE TABLE gmi.provider_followons (
    singleton boolean NOT NULL DEFAULT true UNIQUE CHECK(singleton),
    original text PRIMARY KEY,
    predecessor text NOT NULL,
    previous_until timestamptz NOT NULL,
    decision text NOT NULL,
    evidence text NOT NULL CHECK(evidence ~ '{PIN}' AND evidence<>'{ZERO}'
        AND evidence NOT IN (original,predecessor,decision)),
    approved timestamptz NOT NULL CHECK(isfinite(approved) AND approved<previous_until),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at)
        AND until_at=previous_until+interval '336 hours'),
    ceiling timestamptz NOT NULL CHECK(isfinite(ceiling)),
    first_cycle integer NOT NULL CHECK(first_cycle IN (2,3)),
    previous_approval text REFERENCES gmi.provider_intakes(approval),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(approved<=recorded AND recorded<least(until_at,ceiling)),
    CHECK((first_cycle=2)=(previous_approval IS NULL)),
    CHECK(previous_approval IS NULL OR previous_approval NOT IN
        (original,predecessor,evidence,decision)),
    FOREIGN KEY(original,predecessor,previous_until)
        REFERENCES gmi.provider_renewals(original,evidence,until_at),
    FOREIGN KEY(original,decision)
        REFERENCES gmi.provider_intervals(execution_permit,decision),
    UNIQUE(evidence,decision,until_at)
);
{_protect("provider_followons")}
REVOKE INSERT ON gmi.provider_followons FROM gmi_auth_function_owner;

ALTER TABLE gmi.provider_intervals
    DROP CONSTRAINT provider_clock_probe,
    ADD COLUMN followon text,
    ADD CONSTRAINT provider_followon_clock FOREIGN KEY(followon,decision,ends)
        REFERENCES gmi.provider_followons(evidence,decision,until_at),
    ADD CONSTRAINT provider_interval_clock CHECK (
        (followon IS NULL AND {_ORIGINAL})
        OR (followon IS NOT NULL AND cycle IN (2,3) AND isfinite(ends)
            AND ends-interval '336 hours'>sealed
            AND ends-interval '336 hours'<=accepted+interval '336 hours'
            AND ends-interval '336 hours'<=sealed+interval '168 hours'));
"""


# These conditions stay inside the existing bool_and over all earlier scopes.
# No nullable join may turn a failed history check into an ignored NULL.
_SECOND = """v.sealed=i.ends AND (CASE
                       WHEN f.original IS NULL THEN
                           v.followon IS NULL AND v.ends=b.until_at
                       WHEN f.first_cycle=3 THEN
                           v.followon IS NULL AND v.ends=b.until_at
                           AND k.approval=f.previous_approval
                       ELSE v.followon=f.evidence AND v.ends=f.until_at
                           AND s.starts>=f.recorded
                           AND s.deadline<=least(f.ceiling,f.until_at)
                       END) IS TRUE"""

# Join the continuation by original only. A wrong or expired record must
# reject enrolment even if a shorter scope would fit the SC157 deadline.
_CURRENT = """AND a.deadline<=a.starts+interval '3 hours'
          AND clock_timestamp()<a.deadline
          AND (CASE WHEN f.original IS NULL THEN a.deadline<=b.until_at
               ELSE f.decision=i.decision AND f.predecessor=b.evidence
                AND f.previous_until=b.until_at AND b.recorded<=f.approved
                AND f.recorded<=a.starts AND f.first_cycle<=prior.n+1
                AND a.deadline<=least(f.ceiling,f.until_at)
               END) IS TRUE"""

_OLD_GATE = """(v.ends=i.ends OR (v.ends=i.sealed AND EXISTS(
                  SELECT FROM gmi.provider_renewals ext WHERE ext.original=t.original
                    AND ext.until_at=i.ends AND ext.approved<v.ends)))"""

_GATE = f"""(CASE WHEN i.followon IS NULL THEN
                  NOT EXISTS(SELECT FROM gmi.provider_followons n
                      WHERE n.original=t.original OR n.decision=i.decision)
                  AND {_OLD_GATE}
                ELSE v.ends=i.sealed AND v.accepted=i.accepted
                  AND (v.study,v.gap)=(i.study,i.gap)
                  AND EXISTS(SELECT FROM gmi.provider_followons n
                      JOIN gmi.provider_renewals b ON b.original=n.original
                      WHERE n.original=t.original AND n.decision=i.decision
                        AND n.evidence=i.followon AND n.until_at=i.ends
                        AND i.cycle>=n.first_cycle AND b.recorded<=n.approved
                        AND n.recorded<=s.starts
                        AND s.deadline<=least(n.ceiling,n.until_at))
                END) IS TRUE"""

# The inserts can wait. Recheck the Operator and both stop records on a
# fresh statement, then sample the live clock after all database reads.
_FINAL = f"""{OPERATOR_GUARD}
    SELECT s.starts,least(s.deadline,i.ends,f.ceiling)
      INTO STRICT final_start,final_cut
      FROM gmi.provider_intervals i
      JOIN gmi.provider_scopes s USING(execution_permit)
      JOIN gmi.provider_intakes k USING(execution_permit)
      LEFT JOIN gmi.provider_followons f ON f.decision=i.decision
      WHERE s.request=p_request AND i.execution_permit=p_scope
        AND i.decision=p_decision AND i.followon IS NOT DISTINCT FROM f.evidence
        AND k.approval=p_approval AND k.supplement=p_supplement
        AND k.inserted_xid=pg_current_xact_id()
        AND NOT EXISTS(SELECT FROM gmi.provider_scope_stops
                       WHERE execution_permit=p_scope)
        AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                       WHERE decision=p_decision);
    IF final_cut IS NULL OR clock_timestamp()<final_start
       OR clock_timestamp()>=final_cut
    THEN RAISE EXCEPTION 'Standing intake expired'; END IF;
    RETURN true;"""


def enable() -> str:
    """Retain the SC157 fence, settlement, identity and cumulative limits."""
    sql = standing_extension.enable()
    for old, new in (
        (
            "AS $enable$\nBEGIN",
            "AS $enable$\nDECLARE final_start timestamptz;\n"
            "        final_cut timestamptz;\nBEGIN",
        ),
        ("accepted,sealed,ends,actor)", "accepted,sealed,ends,actor,followon)"),
        (
            "i.accepted,i.ends,b.until_at,i.actor",
            "i.accepted,i.ends,coalesce(f.until_at,b.until_at),i.actor,f.evidence",
        ),
        (
            "JOIN gmi.provider_renewals b ON b.original=i.execution_permit",
            "JOIN gmi.provider_renewals b ON b.original=i.execution_permit\n"
            "        LEFT JOIN gmi.provider_followons f ON f.original=b.original",
        ),
        (
            "AND (v.cycle=1 OR (v.sealed=i.ends AND v.ends=b.until_at",
            "AND (f.original IS NULL OR v.cycle>=f.first_cycle\n"
            "                      OR stop.recorded<=f.recorded)\n"
            "                 AND (v.cycle=1 OR (" + _SECOND,
        ),
        (
            "AND a.deadline<=b.until_at AND a.deadline<=a.starts+interval '3 hours'",
            _CURRENT,
        ),
        (
            "b.evidence,p_approval,p_supplement]) h(v))=12;",
            "b.evidence,p_approval,p_supplement,f.evidence]) h(v))\n"
            "              =CASE WHEN f.original IS NULL THEN 12 ELSE 13 END;",
        ),
        (_OLD_GATE, _GATE),
        ("    RETURN true;", _FINAL),
    ):
        sql = replace_once(sql, old, new)
    return sql
