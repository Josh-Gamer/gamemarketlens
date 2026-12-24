"""Append a reviewed time extension without changing any prior grant or debit.

The original enrolment procedure still requires identical interval times.
A successor beyond that cutoff can only enrol through the authenticated
intake, in the same transaction as its new scope and approval. Both later
cycles use the same boundary, even when the second ends early.
"""

from game_market_intel.storage.postgresql import standing_intake
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Only the reviewed migration may append one record per original scope."""
    return f"""
CREATE TABLE gmi.provider_renewals (
    original text PRIMARY KEY REFERENCES gmi.provider_intake_rules,
    evidence text NOT NULL UNIQUE CHECK(evidence ~ '{PIN}' AND evidence<>'{ZERO}'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at) AND until_at>approved),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
{_protect("provider_renewals")}
REVOKE INSERT ON gmi.provider_renewals FROM gmi_auth_function_owner;
"""


# The existing Operator guard and shared transaction fence precede this block.
# The new row and its intake either both commit or neither does. Prior stops
# allow a new technical interval only while the original decision stays live.
_ENROL = """
    IF NOT EXISTS (SELECT FROM gmi.provider_intervals WHERE execution_permit=p_scope)
    THEN
        INSERT INTO gmi.provider_intervals(
            execution_permit,decision,cycle,study,gap,accepted,sealed,ends,actor)
        SELECT a.execution_permit,i.decision,1+prior.n,i.study,i.gap,
               i.accepted,i.ends,b.until_at,i.actor
        FROM gmi.provider_scopes a
        JOIN gmi.provider_scopes root ON
            (root.origin,root.application,root.owner_id,root.actor)=
            (a.origin,a.application,a.owner_id,a.actor)
        JOIN gmi.provider_intervals i ON i.execution_permit=root.execution_permit
        JOIN gmi.provider_renewals b ON b.original=i.execution_permit
        JOIN gmi.provider_intake_rules r ON r.original=b.original
        CROSS JOIN LATERAL (
            SELECT count(*)::integer n,max(v.cycle) last_cycle,
              sum(s.deadline-s.starts) reserved,
              bool_and(stop.recorded IS NOT NULL AND stop.recorded<=a.starts
                 AND v.actor=i.actor AND v.study=i.study AND v.gap=i.gap
                 AND v.accepted=i.accepted AND s.actor=i.actor
                 AND (s.origin,s.application,s.owner_id)=
                     (root.origin,root.application,root.owner_id)
                 AND (v.cycle=1 OR (v.sealed=i.ends AND v.ends=b.until_at
                      AND k.supplement IS NOT DISTINCT FROM r.proof))) closed
            FROM gmi.provider_intervals v
            JOIN gmi.provider_scopes s USING(execution_permit)
            LEFT JOIN gmi.provider_scope_stops stop USING(execution_permit)
            LEFT JOIN gmi.provider_intakes k USING(execution_permit)
            WHERE v.decision=i.decision
        ) prior
        WHERE i.decision=p_decision AND i.cycle=1 AND i.actor=root.actor
          AND r.first_cycle=2 AND r.proof=p_supplement
          AND b.approved>=i.sealed AND b.approved<i.ends
          AND i.ends<=a.starts AND b.approved<=b.recorded AND b.recorded<=a.starts
          AND i.ends<b.until_at AND b.until_at<=i.accepted+interval '336 hours'
          AND b.until_at<=i.ends+interval '168 hours'
          AND prior.n IN (1,2) AND prior.n=prior.last_cycle
          AND prior.closed AND prior.reserved+(a.deadline-a.starts)<=interval '10 hours'
          AND NOT EXISTS (
              SELECT FROM gmi.provider_intervals p
              JOIN gmi.provider_scopes q USING(execution_permit)
              WHERE p.decision=i.decision AND p.cycle=2 AND (
                  EXISTS (
                      SELECT FROM gmi.provider_tasks t
                      WHERE t.execution_permit=p.execution_permit
                        AND t.deadline>a.starts
                        AND NOT EXISTS (SELECT FROM gmi.provider_tasks u
                                        WHERE u.supersedes=t.parent)
                        AND NOT EXISTS (SELECT FROM gmi.provider_deliveries d
                                        WHERE d.parent=t.parent))
                  OR EXISTS (
                      SELECT FROM jsonb_array_elements(
                          gmi.provider_interval_receipt(
                              q.request,p.execution_permit,p.decision)->'history'
                      ) item
                      WHERE (item->>'expires')::timestamptz>a.deadline
                         OR (item->>'cycle')::integer=2 AND (
                             CASE WHEN (item->>'claimed')::boolean THEN
                                 (item->>'registered')::boolean
                                 AND (item->>'closed_stage')::boolean
                                 AND (item->>'igdb_reconciled')::boolean
                                 AND (item->>'delivered')::boolean
                                 AND (item->>'lane'<>'name' OR (
                                     (item->>'search_settled')::boolean
                                     AND NOT (item->>'search_failed')::boolean))
                             ELSE (item->>'expires')::timestamptz<=a.starts END
                         ) IS NOT TRUE)))
          AND a.execution_permit=p_scope AND a.request=p_request
          AND a.inserted_xid=pg_current_xact_id() AND a.starts<=clock_timestamp()
          AND a.purpose LIKE 'product:%'
          AND string_to_array(substr(a.purpose,9),',')
              <@ ARRAY['name','identity','profile','image']
          AND a.period_seconds BETWEEN 1 AND 600 AND a.turns<=17
          AND a.deadline<=b.until_at AND a.deadline<=a.starts+interval '3 hours'
          AND (SELECT count(DISTINCT v) FROM unnest(ARRAY[
              p_decision,i.gap,i.study,p_scope,a.application,a.security_review,
              a.compatibility_review,a.isolation,a.risk_decision,
              b.evidence,p_approval,p_supplement]) h(v))=12;
        IF NOT FOUND THEN RAISE EXCEPTION 'No reviewed renewal'; END IF;
    END IF;
"""


def enable(*, restore: bool = False) -> str:
    """Keep the original procedure identity, grants and withdrawal checks."""
    name = "CREATE FUNCTION gmi.provider_enable_intake("
    sql = replace_once(
        standing_intake.enable(), name, name.replace("CREATE", "CREATE OR REPLACE")
    )
    if restore:
        return sql
    insert = "    INSERT INTO gmi.provider_intakes("
    sql = replace_once(sql, insert, _ENROL + insert)
    return replace_once(
        sql,
        "AND v.ends=i.ends AND v.actor=i.actor",
        """AND v.actor=i.actor
              AND (v.ends=i.ends OR (v.ends=i.sealed AND EXISTS(
                  SELECT FROM gmi.provider_renewals ext WHERE ext.original=t.original
                    AND ext.until_at=i.ends AND ext.approved<v.ends)))""",
    )
