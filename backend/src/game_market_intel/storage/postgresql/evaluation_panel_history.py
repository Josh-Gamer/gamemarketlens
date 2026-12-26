"""Match the closed research ledger without reading an old blind payload.

The accounting digest is recomputed from database facts, separately from
the signed service history and case projection. Admission must reproduce
all three. Nothing here grants runtime table access, resolves the contact,
or makes a stopped ticket executable.
"""

from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    BLIND_LIMIT,
    TOTAL_LIMIT,
)

LEGACY = "6ed36b436f1eba0c8d993d624329770b8c7095219591c65d8fa9a6b1132c6f0c"
HISTORY = "evaluation_panel_history(uuid,uuid)"

# Only immutable physical research addresses. The four invalid results
# include the paid predecessor later recovered under the key-order rule.
# Its recovery receipt is independently verified in the complete case replay.
_ADDRESSES = """
    SELECT jsonb_array_elements_text(
        (link->'operations') || jsonb_build_array(link#>>'{draft,operation}')
        || (link#>'{review,operations}') || jsonb_build_array(link#>>'{review,failed}',
            link#>>'{recovery,operation}') || (link#>'{recheck,operations}')
        || jsonb_build_array(link#>>'{recheck,failed}') || (link#>'{sealed,operations}')
        || (link#>'{lookup_retry,comparison,operations}')
        || jsonb_build_array(link#>>'{lookup_retry,third,operation}')
        || (doc#>'{frozen,operations}') || jsonb_build_array(doc#>>'{frozen,failed}')
    )::uuid AS operation FROM source
    UNION ALL
    SELECT v.operation FROM source s
    JOIN gmi.evaluation_positions v ON v.ticket=s.second_ticket
        AND v.sample=s.sample AND v.position=v.slot AND v.slot BETWEEN 8 AND 23
"""

_BOOKS = """
    SELECT v.operation,x.state,x.consumed,
        jsonb_build_array(v.operation,v.ticket,v.slot,v.sample,v.pin,v.request,
            h.issued,h.dispatched,h.account_day,
            encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
            x.state,x.recorded,x.evidence,x.consumed,x.bill,
            posts.items,contacts.items,checks.items) AS item
    FROM addresses a JOIN gmi.evaluation_positions v USING(operation)
    JOIN gmi.evaluation_tickets t USING(ticket)
    JOIN gmi.evaluation_plans p ON p.study=t.study
    JOIN gmi.evaluation_results x USING(operation)
    LEFT JOIN gmi.evaluation_holds h USING(operation)
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(b) ORDER BY b.reason) AS items,
            max(b.held_change) AS reserved,
            count(*) AS n, sum(b.held_change) AS held,sum(b.spent_change) AS spent,
            count(*) FILTER(WHERE b.reason IN ('reserve','settle')
                AND b.account_day=h.account_day
                AND ((b.reason='reserve' AND b.spent_change=0
                    AND b.held_change>=x.consumed)
                OR (b.reason='settle' AND b.spent_change=x.consumed
                    AND b.held_change<0))) AS accounted
        FROM gmi.evaluation_postings b WHERE b.operation=v.operation
    ) posts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(c)-'transition_xid' ORDER BY c.ordinal) AS items,
            count(*) AS n,max(c.ordinal) AS last,
            count(*) FILTER(WHERE c.status='completed') AS complete,
            bool_and((c.received BETWEEN c.checked AND x.recorded
                AND c.checked>=c.issued AND c.fingerprint IS NOT NULL) IS TRUE) AS done
        FROM gmi.evaluation_contacts c WHERE c.operation=v.operation
    ) contacts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(k) ORDER BY k.reason) AS items,
            count(*) AS n,
            count(DISTINCT k.reason) FILTER (WHERE k.reason IN (
                'reserve','dispatch','confirm') AND k.ticket=v.ticket
                AND k.checked BETWEEN h.issued AND x.recorded
                AND k.exposure=posts.reserved) AS checked
        FROM gmi.evaluation_risk_checks k WHERE k.operation=v.operation
    ) checks
    WHERE p.owner_id=who AND p.trial_id=(SELECT trial FROM source)
        AND t.lane IN (1,2) AND v.position=v.slot AND v.slot BETWEEN 1 AND 23
        AND x.recorded BETWEEN t.opens AND t.stopped
        AND ((x.state='skipped' AND v.request IS NULL AND h.operation IS NULL
              AND posts.n=0 AND contacts.n=0 AND checks.n=0)
          OR (x.state IN ('answered','invalid') AND v.request IS NOT NULL
              AND h.dispatched BETWEEN h.issued AND x.recorded
              AND h.response_id IS NOT NULL AND x.consumed>0
              AND posts.n=2 AND posts.accounted=2 AND posts.held=0
              AND posts.spent=x.consumed AND checks.n=3 AND checks.checked=3
              AND contacts.done AND contacts.complete=1 AND contacts.n=contacts.last+1
              AND contacts.items->-1->>'status'='completed'))
"""

# The enrollment preflight measures this exact projection in UTC. Compare
# against that immutable baseline on every new use. Never learn it in situ.
LEDGER = f"""
WITH source AS MATERIALIZED (
    SELECT p.trial_id AS trial,p.seal,p.withdrawn,first_lane.binding AS first_binding,
        first_lane.stopped AS first_end,second_lane.ticket AS second_ticket,
        second_lane.stopped AS second_end,r.samples[2] AS sample,
        att.pin,att.proof,att.checksum,att.approved,pair.head,
        page.doc,page.doc->'continuation' AS link
    FROM gmi.evaluation_plans p
    JOIN gmi.evaluation_packets packet ON packet.study=p.study
        AND p.seal=encode(sha256(packet.packet),'hex')
    CROSS JOIN LATERAL (
        SELECT convert_from(packet.packet,'UTF8')::jsonb doc OFFSET 0) page
    JOIN gmi.evaluation_rosters r ON r.study=p.study AND p.owner_id=r.owner_id
        AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn
        AND r.deadline=p.deadline AND cardinality(r.samples)=2
        AND r.budget=page.doc->'budget'
    JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
        AND stop.decided=p.withdrawn
    JOIN gmi.evaluation_tickets first_lane ON first_lane.study=p.study
        AND first_lane.lane=1
        AND first_lane.ticket::text=page.doc#>>'{{continuation,ticket}}'
    JOIN gmi.evaluation_drafts d ON d.ticket=first_lane.ticket AND d.frozen_retry
        AND d.approved=first_lane.stopped AND d.expires=p.deadline
    JOIN gmi.evaluation_tickets second_lane ON second_lane.study=p.study
        AND second_lane.lane=2 AND second_lane.opens>=first_lane.stopped
    JOIN gmi.evaluation_attestations att ON att.ticket=second_lane.ticket
        AND att.pin=encode(sha256(att.document),'hex')
    JOIN gmi.evaluation_entries rubric ON rubric.ticket=att.ticket
        AND rubric.kind='inventory' AND rubric.position=3 AND rubric.prior=att.prior
        AND rubric.evidence=att.proof AND rubric.checksum=att.checksum
        AND rubric.recorded>=att.approved
    JOIN gmi.evaluation_entries pair ON pair.ticket=att.ticket AND pair.kind='pair'
        AND pair.position=23
        AND pair.recorded BETWEEN rubric.recorded AND second_lane.stopped
    JOIN gmi.evaluation_tickets blind ON blind.study=p.study AND blind.lane=0
        AND blind.ticket=prior_task AND blind.stopped=p.withdrawn
        AND blind.opens>=second_lane.stopped
    WHERE p.owner_id=who AND p.study=prior_study
        AND page.doc#>>'{{order,rules,review_protocol}}'='{LEGACY}'
        AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e
            WHERE e.ticket=att.ticket AND e.seq>pair.seq)
        AND (SELECT count(*) FROM gmi.evaluation_positions v
            WHERE v.ticket=second_lane.ticket)=16
), addresses AS MATERIALIZED ({_ADDRESSES}), books AS MATERIALIZED ({_BOOKS})
SELECT encode(sha256(convert_to(jsonb_build_array(
    (SELECT to_jsonb(s)-'doc'-'link' FROM source s),
    jsonb_agg(item ORDER BY operation))::text,'UTF8')),'hex')
FROM books
HAVING count(*)=49 AND count(DISTINCT operation)=49
    AND count(*) FILTER(WHERE state='invalid')=4
    AND count(*) FILTER(WHERE state='skipped')=4
    AND count(*) FILTER(WHERE state='answered')=41
    AND sum(consumed)=expected_paid AND expected_paid>0
    AND expected_paid+{BLIND_LIMIT}::bigint<={TOTAL_LIMIT}::bigint
"""


def definitions() -> str:
    return f"""
CREATE FUNCTION gmi.evaluation_panel_history(who uuid,study_id uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET datestyle='ISO, MDY' SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4
AS $history$
DECLARE
    prior_study uuid;
    prior_task uuid;
    expected text;
    expected_paid bigint;
    observed text;
BEGIN
    SELECT g.old_study,g.old_task,g.ledger_pin,g.research_paid
        INTO prior_study,prior_task,expected,expected_paid
    FROM gmi.evaluation_panel_r2 g
    JOIN gmi.evaluation_mandates m ON m.study=g.study AND m.owner_id=g.owner_id
        AND m.seal=g.seal AND m.deadline>=g.deadline
    JOIN gmi.evaluation_plans p ON p.study=g.old_study AND p.owner_id=g.owner_id
        AND p.trial_id=m.trial_id AND p.withdrawn<=clock_timestamp()
    WHERE g.owner_id=who AND g.study=study_id AND g.protocol_hash='{PROTOCOL}'
      AND g.deadline>clock_timestamp()
      AND gmi.evaluation_panel_isolated(who,g.old_study,g.old_task) IS TRUE;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT ({LEDGER}) INTO observed;
    RETURN (observed=expected) IS TRUE;
END
$history$;
REVOKE ALL ON FUNCTION gmi.{HISTORY} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{HISTORY} TO gmi_auth_function_owner;
"""
