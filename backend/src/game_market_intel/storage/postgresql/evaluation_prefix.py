"""PostgreSQL custody for two paid predecessors of a new study.

Only the existing control principal can endorse the immutable mapping. The
paired reference has no balance or dispatch operation. The independently
reviewed registration, source rights and current worker fence are all needed.
"""

import re

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

ENDORSE = (
    "study_prefix(uuid,uuid,uuid,uuid,uuid,uuid,text,text,text,text,"
    "text,text,text,timestamptz)"
)
BASIS = "evaluation_prefix_basis(uuid,uuid,uuid,uuid,uuid,uuid)"
CREDIT = "evaluation_prefix_count(uuid,uuid)"


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_prefixes (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_tickets,
    original uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_tickets,
    first_op uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_results,
    second_op uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_results,
    consent uuid NOT NULL UNIQUE,
    basis text NOT NULL UNIQUE,
    rights text NOT NULL UNIQUE,
    carry text NOT NULL UNIQUE,
    actor text NOT NULL,
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>approved),
    approved_tx xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(original<>ticket AND first_op<>second_op),
    CHECK(basis ~ '^[0-9a-f]{{64}}$' AND rights ~ '^[0-9a-f]{{64}}$'
        AND carry ~ '^[0-9a-f]{{64}}$' AND actor ~ '^[0-9a-f]{{64}}$')
);
{_protect("evaluation_prefixes")}
"""


# The custodian independently checks the typed account/site/day ledgers,
# rights and original content before pinning this projection. No document
# bytes, provider response identifiers or newly dated transactions returned.
BASIS_QUERY = """
WITH origin_calls AS (
    SELECT c.sample,jsonb_agg(jsonb_build_array(c.slot,c.permit,c.binding,c.issued,
        z.observed,z.status,z.complete,z.received,z.cost_nano) ORDER BY c.slot) trace
    FROM gmi.evaluation_tickets ot
    JOIN gmi.evaluation_rosters roster USING(study)
    JOIN gmi.evaluation_source_calls c ON c.sample=roster.samples[1]
    LEFT JOIN gmi.evaluation_source_results z USING(permit)
    WHERE ot.ticket=:origin
    GROUP BY c.sample
    HAVING count(*)=17
       AND count(*) FILTER(WHERE c.slot=17 AND z.permit IS NULL)=1
       AND count(*) FILTER(WHERE c.slot<=16 AND z.status=200
           AND z.complete AND z.cost_nano=0)=16
), material AS (
    SELECT d.ticket,d.sample,array_agg(d.slot ORDER BY d.slot) AS slots,
        jsonb_agg(jsonb_build_array(d.slot,d.binding,encode(d.checksum,'hex'),
            d.prior,d.recorded) ORDER BY d.slot) evidence
    FROM gmi.evaluation_projections d
    WHERE d.ticket=:origin
    GROUP BY d.ticket,d.sample
), paid AS (
    SELECT v.ticket,v.sample,sum(x.consumed) spent,
        jsonb_agg(jsonb_build_array(v.operation,v.position,v.pin,v.request,
            x.evidence,x.consumed,h.account_day,h.issued,h.dispatched,
            encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
            x.recorded,x.bill,a.prior,a.balances,b.prior,b.balances,
            req.head,ans.head) ORDER BY v.position) ledger
    FROM gmi.evaluation_positions v
    JOIN gmi.evaluation_results x USING(operation)
    JOIN gmi.evaluation_holds h USING(operation)
    JOIN gmi.evaluation_postings a ON a.operation=v.operation AND a.reason='reserve'
    JOIN gmi.evaluation_postings b ON b.operation=v.operation AND b.reason='settle'
    JOIN gmi.evaluation_entries req ON req.ticket=v.ticket AND req.kind='request'
        AND req.position=v.position AND req.checksum=v.request AND req.evidence=v.pin
    JOIN gmi.evaluation_entries ans ON ans.ticket=v.ticket AND ans.kind='response'
        AND ans.position=v.position AND ans.checksum=x.evidence
        AND ans.evidence=x.evidence
    WHERE v.ticket=:origin AND v.slot=v.position AND x.state='answered'
        AND (v.position,v.operation) IN ((1,:first_op),(2,:second_op))
        AND h.response_id IS NOT NULL AND h.dispatched<=x.recorded
        AND a.account_day=h.account_day AND b.account_day=h.account_day
        AND a.held_change>0 AND a.held_change=-b.held_change
        AND a.spent_change=0 AND b.spent_change=x.consumed
        AND x.consumed<=a.held_change
    GROUP BY v.ticket,v.sample HAVING count(*)=2
)
SELECT encode(sha256(convert_to(jsonb_build_array(
    'completed-prefix-basis-v1',p.owner_id,p.trial_id,p.seal,t.ticket,
    t.binding,s.sample,p.withdrawn,f.trace,m.evidence,b.ledger,n.seal,k.ticket,
    k.binding,r.samples,r.approval,r.day_receipt)::text,'UTF8')),'hex')
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans p ON p.study=t.study
JOIN gmi.evaluation_rosters old ON old.study=p.study
JOIN gmi.evaluation_packets src ON src.study=p.study
JOIN gmi.evaluation_source_windows s ON s.sample=old.samples[1]
JOIN origin_calls f ON f.sample=s.sample
JOIN material m ON m.sample=s.sample AND m.ticket=t.ticket
JOIN paid b ON b.ticket=t.ticket AND b.sample=s.sample
JOIN gmi.evaluation_tickets k ON k.ticket=:destination
JOIN gmi.evaluation_plans n ON n.study=k.study
JOIN gmi.evaluation_rosters r ON r.study=k.study
JOIN gmi.evaluation_packets dst ON dst.study=k.study
CROSS JOIN LATERAL (SELECT convert_from(src.packet,'UTF8')::jsonb AS prev,
    convert_from(dst.packet,'UTF8')::jsonb AS curr) packets
CROSS JOIN LATERAL (SELECT curr->'continuation' AS intent) resumable
WHERE t.ticket=:origin AND k.lane=1 AND t.lane=1
    AND prev->>'version'='paired-registration-v1' AND NOT (prev ? 'continuation')
    AND curr->>'version'='paired-continuation-v1'
    AND intent->>'origin'=t.ticket::text AND intent->>'ticket'=k.ticket::text
    AND intent->>'original_seal'=p.seal
    AND intent->'operations'=jsonb_build_array(CAST(:first_op AS uuid),
                                             CAST(:second_op AS uuid))
    AND (intent->>'until')::timestamptz=n.deadline
    AND intent->>'allocation' ~ '^[a-f0-9]{64}$'
    AND intent->>'terms' ~ '^[a-f0-9]{64}$'
    AND intent->>'terms' NOT IN (intent->>'allocation',p.seal,repeat('0',64))
    AND intent->>'allocation' NOT IN (p.seal,repeat('0',64))
    AND (curr#>>'{order,rules,max_seconds}')::integer BETWEEN 1
        AND (prev#>>'{order,rules,max_seconds}')::integer
    -- Canonical Rules omit only the original five-comparison default.
    AND (CASE WHEN (curr#>'{order,rules}') ? 'maximum_comparisons'
              THEN (curr#>>'{order,rules,maximum_comparisons}')::integer
              ELSE 5 END) BETWEEN 1 AND
        (CASE WHEN (prev#>'{order,rules}') ? 'maximum_comparisons'
              THEN (prev#>>'{order,rules,maximum_comparisons}')::integer
              ELSE 5 END)
    AND curr->'budget'=r.budget AND prev->'budget'=old.budget
    AND NOT EXISTS (
        SELECT FROM (VALUES('phases',7),('items',41)) caps(name,items)
        WHERE (jsonb_array_length(r.budget->caps.name)=caps.items
           AND jsonb_array_length(old.budget->caps.name)=caps.items) IS NOT TRUE
           OR EXISTS (
             SELECT FROM generate_series(0,caps.items-1) i
             WHERE (jsonb_typeof(r.budget->caps.name->i)='number'
               AND jsonb_typeof(old.budget->caps.name->i)='number'
               AND (r.budget->caps.name->>i)::bigint BETWEEN 1
                   AND (old.budget->caps.name->>i)::bigint) IS NOT TRUE))
    AND old.owner_id=:who AND p.owner_id=old.owner_id AND s.owner_id=p.owner_id
    AND r.owner_id=p.owner_id AND n.owner_id=p.owner_id
    AND s.study=p.study AND s.trial_id=p.trial_id AND old.trial_id=p.trial_id
    AND n.trial_id=p.trial_id AND r.trial_id=p.trial_id AND p.trial_id=:trial
    AND s.approval=old.approval AND t.stopped=p.withdrawn
    AND s.stopped_at<=p.withdrawn AND old.stopped=p.withdrawn
    AND p.withdrawn<=r.opens AND k.opens>=r.opens AND k.deadline<=n.deadline
    AND cardinality(r.samples)=cardinality(old.samples)
    AND p.study<>n.study AND p.seal<>n.seal AND old.approval<>r.approval
    AND NOT (old.samples && r.samples)
    AND old.day_receipt IS NOT DISTINCT FROM p.day_receipt
    AND r.day_receipt IS NOT DISTINCT FROM n.day_receipt
    AND r.approval IS DISTINCT FROM p.day_receipt AND r.approval<>repeat('0',64)
    AND ((n.day_receipt IS NULL AND r.budget->'daily'='null'::jsonb)
      OR (p.day_receipt IS NOT NULL AND n.day_receipt IS NOT NULL
          AND n.day_receipt NOT IN (old.approval,p.day_receipt,repeat('0',64))
          AND r.budget#>>'{daily,receipt}'=n.day_receipt
          AND old.budget#>>'{daily,receipt}'=p.day_receipt
          AND (r.budget#>>'{daily,nano}')::bigint BETWEEN 1
                AND (old.budget#>>'{daily,nano}')::bigint))
    AND encode(sha256(src.packet),'hex')=p.seal
    AND encode(sha256(dst.packet),'hex')=n.seal
    AND (SELECT jsonb_agg(x-'sample'-'notice' ORDER BY i)
         FROM jsonb_array_elements(convert_from(src.packet,'UTF8')::jsonb->'targets')
         WITH ORDINALITY AS items(x,i)) =
        (SELECT jsonb_agg(x-'sample'-'notice' ORDER BY i)
         FROM jsonb_array_elements(convert_from(dst.packet,'UTF8')::jsonb->'targets')
         WITH ORDINALITY AS items(x,i))
    AND m.slots = ARRAY[1,5,9,10,14]
    AND (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=t.ticket)=2
    AND (SELECT count(*) FROM gmi.evaluation_postings j
         JOIN gmi.evaluation_positions z USING(operation) WHERE z.ticket=t.ticket)=4
    AND (r.budget->>'total')::bigint+b.spent<=(old.budget->>'total')::bigint
    AND (r.budget->>'research')::bigint+b.spent<=(old.budget->>'research')::bigint
    AND (r.budget->>'review')::bigint<=(old.budget->>'review')::bigint
"""


def internals() -> str:
    """Schema owner's functions. The basis can also be read by a scoped auditor."""
    args = ("who", "trial", "origin", "destination", "first_op", "second_op")
    query = re.sub(
        r"(?<!:):([a-z_]+)", lambda m: f"${args.index(m[1]) + 1}", BASIS_QUERY
    )
    return f"""
CREATE FUNCTION gmi.{BASIS} RETURNS text
LANGUAGE sql STABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $basis$
{query}
$basis$;
REVOKE ALL ON FUNCTION gmi.{BASIS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{BASIS} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_prefix_count(who uuid,task uuid)
RETURNS integer LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $count$
DECLARE
    row_data gmi.evaluation_prefixes%ROWTYPE;
    trial uuid; first_ticket uuid; packet jsonb; lane_no integer;
BEGIN
    SELECT p.trial_id,first_lane.ticket,convert_from(k.packet,'UTF8')::jsonb,t.lane
    INTO STRICT trial,first_ticket,packet,lane_no
        FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_plans p USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_tickets first_lane
          ON first_lane.study=t.study AND first_lane.lane=1
        WHERE t.ticket=task AND p.owner_id=who AND r.owner_id=who
          AND p.seal=encode(sha256(k.packet),'hex')
          AND p.withdrawn IS NULL AND r.stopped IS NULL
          AND p.deadline>clock_timestamp();
    SELECT * INTO row_data FROM gmi.evaluation_prefixes WHERE ticket=first_ticket;
    IF packet->>'version'='paired-registration-v1' AND NOT (packet ? 'continuation')
       AND NOT FOUND THEN RETURN 0; END IF;
    IF NOT FOUND OR packet->>'version' IS DISTINCT FROM 'paired-continuation-v1'
       OR row_data.approved_tx IS NOT DISTINCT FROM pg_current_xact_id_if_assigned()
       OR row_data.expires<=clock_timestamp()
       OR row_data.approved>clock_timestamp()
       OR EXISTS (SELECT FROM gmi.evaluation_positions
                  WHERE ticket=first_ticket AND (slot<3 OR position<3))
       OR row_data.basis IS DISTINCT FROM gmi.evaluation_prefix_basis(
            who,trial,row_data.original,first_ticket,
            row_data.first_op,row_data.second_op)
    THEN RAISE EXCEPTION 'Unconfirmed prior slots'; END IF;
    RETURN CASE WHEN lane_no=1 THEN 2 ELSE 0 END;
END
$count$;
REVOKE ALL ON FUNCTION gmi.{CREDIT} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CREDIT} TO gmi_auth_function_owner;
"""


def endorse() -> str:
    """No public gateway. Approve only before any work on the destination."""
    return f"""
CREATE FUNCTION gmi.study_prefix(
    p_request uuid,p_owner uuid,p_origin uuid,p_task uuid,p_first uuid,p_second uuid,
    p_old text,p_seal text,p_release text,p_head text,p_basis text,p_rights text,
    p_carry text,p_expires timestamptz
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $endorse$
DECLARE
    trial uuid; stamp timestamptz;
BEGIN
{OPERATOR_GUARD}
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR current_setting('transaction_isolation')<>'read committed'
       OR p_request IN (p_owner,p_origin,p_task,p_first,p_second)
       OR (SELECT count(DISTINCT h) FROM unnest(ARRAY[p_old,p_seal,p_head,
            p_basis,p_rights,p_carry]) h
            WHERE h ~ '^[0-9a-f]{{64}}$' AND h<>repeat('0',64))<>6
       OR p_release IS NULL OR p_release !~ '^[0-9a-f]{{40}}$'
       OR p_expires IS NULL OR NOT isfinite(p_expires)
    THEN RAISE EXCEPTION 'Incomplete prefix decision'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT p.trial_id INTO STRICT trial FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_plans p USING(study)
        JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_decisions d ON d.study=p.study AND d.lane=1
        JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
        WHERE t.ticket=p_task AND t.lane=1 AND t.binding=p_head
          AND t.stopped IS NULL AND p.owner_id=p_owner AND p.seal=p_seal
          AND p.withdrawn IS NULL AND r.stopped IS NULL AND p_expires=p.deadline
          AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions
                          WHERE request_id=p_request)
          AND q.owner_user_id=p_owner AND q.state='ready'
          AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release
        FOR UPDATE OF t,p;
    stamp:=clock_timestamp();
    IF p_expires<=stamp OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,trial) IS DISTINCT FROM true
       OR NOT EXISTS (SELECT FROM gmi.evaluation_tickets
         WHERE ticket=p_task AND opens<=stamp AND deadline>stamp)
       OR NOT EXISTS (SELECT FROM gmi.evaluation_tickets
         JOIN gmi.evaluation_plans USING(study)
         WHERE ticket=p_origin AND seal=p_old)
       OR EXISTS (SELECT FROM gmi.evaluation_leases l WHERE l.ticket=p_task)
       OR EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=p_task)
       OR EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=p_task)
       OR EXISTS (SELECT FROM gmi.evaluation_source_calls c
         JOIN gmi.evaluation_source_windows w USING(sample)
         JOIN gmi.evaluation_tickets t USING(study) WHERE t.ticket=p_task)
       OR p_basis IS DISTINCT FROM gmi.evaluation_prefix_basis(
           p_owner,trial,p_origin,p_task,p_first,p_second)
    THEN RAISE EXCEPTION 'Wrong original or destination'; END IF;
    INSERT INTO gmi.evaluation_prefixes
        (ticket,original,first_op,second_op,consent,basis,rights,carry,actor,
         approved,expires)
        VALUES(p_task,p_origin,p_first,p_second,p_request,p_basis,p_rights,p_carry,
            encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),stamp,p_expires);
    -- Include linked spend in the third item's shared phase before any use.
    IF NOT EXISTS (
        SELECT FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE t.ticket=p_task AND gmi.evaluation_within(
            p_owner,t.study,r.samples[1],3,{charges()[2]}::bigint) IS TRUE)
    THEN RAISE EXCEPTION 'Unfunded successor'; END IF;
    RETURN true;
END
$endorse$;
REVOKE ALL ON FUNCTION gmi.{ENDORSE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENDORSE} TO gmi_operator_runtime;
"""
