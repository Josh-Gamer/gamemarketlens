"""One append-only, operator-attested final review, never a model settlement."""

from game_market_intel.storage.postgresql import (
    evaluation_cited,
    evaluation_retained,
    review_transfer_upgrade,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

PROTOCOL = "f392c66b37256338088f86ebb16a694ee0de8c8c5f8dfc7c6ffd956733186ab3"
STORE = "study_restore_order(uuid,uuid,uuid,text,text,text,timestamptz,jsonb,bytea)"
_ROUTE = _Route("key_order", evaluation_cited._FIELDS, "bytea", "")
READ = _ROUTE.signature

STORAGE = f"""
CREATE TABLE gmi.evaluation_key_orders (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_drafts,
    operation uuid UNIQUE NOT NULL REFERENCES gmi.evaluation_positions,
    request_id uuid UNIQUE NOT NULL,
    authority text NOT NULL UNIQUE CHECK(authority ~ '^[0-9a-f]{{64}}$'),
    actor text NOT NULL CHECK(actor ~ '^[0-9a-f]{{64}}$'),
    reviewed_at timestamptz NOT NULL CHECK(isfinite(reviewed_at)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>reviewed_at),
    proof jsonb NOT NULL CHECK(jsonb_typeof(proof)='object'),
    document bytea NOT NULL CHECK(octet_length(document) BETWEEN 1 AND 1048576
        AND (encode(sha256(document),'hex')=proof->>'product') IS TRUE),
    approved_tx xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("evaluation_key_orders")}
"""

# Included in the transfer proof AND in each replay of the credit check.
VERIFIED = """
EXISTS (SELECT FROM gmi.evaluation_key_orders product12
    WHERE product12.ticket=paid12.ticket
      AND product12.operation=failed_op.operation
      AND product12.proof=recovery_link
      AND product12.reviewed_at>=b.withdrawn
      AND product12.reviewed_at<=next_roster.opens
      AND product12.expires>=new_plan.deadline
      AND product12.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
      AND encode(sha256(product12.document),'hex')=recovery_link->>'product')
"""

# Only a single closed replacement with the original field-order refusal is
# eligible. Reconcile the entry chain and both budget movements. Independent
# validation owns the content, source rights, frozen graph and stop decision.
_WRITE = f"""
CREATE FUNCTION gmi.study_restore_order(
    p_request uuid,p_owner uuid,p_task uuid,p_seal text,p_release text,
    p_authority text,p_expires timestamptz,p_proof jsonb,p_document bytea
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $restore$
DECLARE
    target uuid; stamp timestamptz; checked jsonb;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_owner IS NULL OR p_task IS NULL OR p_owner=p_task
       OR p_request IN (p_task,p_owner) OR p_release IS NULL
       OR p_release !~ '^[a-f0-9]{{40}}$' OR p_seal IS NULL
       OR p_authority IS NULL OR p_authority !~ '^[a-f0-9]{{64}}$'
       OR p_authority=repeat('0',64) OR p_authority=p_seal
       OR p_expires IS NULL OR NOT isfinite(p_expires)
       OR p_document IS NULL OR octet_length(p_document) NOT BETWEEN 1 AND 1048576
       OR convert_from(p_document,'UTF8') IS NOT JSON OBJECT WITH UNIQUE KEYS
       OR p_proof IS NULL OR jsonb_typeof(p_proof)<>'object'
    THEN RAISE EXCEPTION 'Incomplete order recovery'; END IF;
    checked:=convert_from(p_document,'UTF8')::jsonb;
    IF (checked->>'language'='en' AND checked-ARRAY[
           'decisions','graph_sha256','material_sha256','language']='{{}}'::jsonb
       AND checked->>'graph_sha256' ~ '^[a-f0-9]{{64}}$'
       AND checked->>'material_sha256' ~ '^[a-f0-9]{{64}}$'
       AND jsonb_array_length(checked->'decisions') BETWEEN 1 AND 144
       AND p_proof->>'output' ~ '^[a-f0-9]{{64}}$'
       AND p_proof->>'output'<>repeat('0',64)
       AND p_proof->>'decision' IN ('usable','returned','disputed')) IS NOT TRUE
    THEN RAISE EXCEPTION 'Invalid order recovery'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT v.operation INTO STRICT target
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_plans p USING(study)
    JOIN gmi.evaluation_packets k USING(study)
    JOIN gmi.evaluation_rosters r USING(study)
    JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket
    JOIN gmi.evaluation_attestations a ON a.ticket=t.ticket
    JOIN gmi.evaluation_entries i ON i.ticket=t.ticket AND i.kind='inputs' AND i.seq=4
    JOIN LATERAL (SELECT * FROM gmi.evaluation_entries
        WHERE ticket=t.ticket AND kind='request' AND seq=5 OFFSET 0) q ON true
    JOIN gmi.evaluation_entries j ON j.ticket=t.ticket AND j.kind='dispatch' AND j.seq=6
    JOIN LATERAL (SELECT * FROM gmi.evaluation_entries
        WHERE ticket=t.ticket AND kind='response' AND seq=7 OFFSET 0) e ON true
    JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.position=12 AND v.slot=12
    JOIN gmi.evaluation_holds h ON h.operation=v.operation
    JOIN gmi.evaluation_results z ON z.operation=v.operation
    JOIN gmi.evaluation_postings u ON u.operation=v.operation AND u.reason='settle'
    JOIN gmi.evaluation_postings debit ON debit.operation=v.operation
        AND debit.reason='reserve'
    JOIN gmi.evaluation_contacts c ON c.operation=v.operation AND c.ordinal=1
    WHERE t.ticket=p_task AND t.lane=1 AND p.seal=p_seal AND p.owner_id=p_owner
        AND p.seal=encode(sha256(k.packet),'hex')
        AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release
        AND t.stopped=p.withdrawn AND r.stopped=p.withdrawn AND r.owner_id=p_owner
        AND d.reviewed AND NOT d.verified12 AND gmi.evaluation_tip(t.ticket)=e.head
        AND a.approved<=i.recorded AND i.position=7 AND v.sample=r.samples[1]
        AND q.position=12 AND j.position=12 AND e.position=12
        AND q.prior=i.head AND j.prior=q.head AND e.prior=j.head
        AND q.evidence=v.pin AND j.evidence=v.pin AND q.checksum=v.request
        AND q.checksum=encode(sha256(q.content),'hex')
        AND encode(sha256(convert_to(convert_from(q.content,'UTF8')::jsonb
            #>>'{{envelope,instructions}}','UTF8')),'hex')
            ='{review_transfer_upgrade.PROTOCOL}'
        AND e.checksum=e.evidence AND e.evidence=z.evidence
        AND e.checksum=encode(sha256(e.content),'hex')
        AND z.state='invalid' AND z.recorded<=p.withdrawn AND z.consumed>0
        AND convert_from(e.content,'UTF8')::jsonb->'failure'
            =jsonb_build_object('code','fields')
        AND convert_from(e.content,'UTF8')::jsonb->'value'='null'::jsonb
        AND c.status='completed' AND c.received BETWEEN h.dispatched AND p.withdrawn
        AND c.checked IS NOT NULL AND c.head=j.head
        AND convert_from(e.content,'UTF8')::jsonb#>>'{{remote,response_id}}'
            =h.response_id
        AND convert_from(e.content,'UTF8')::jsonb#>>'{{remote,response_sha256}}'
            =c.fingerprint
        AND convert_from(e.content,'UTF8')::jsonb#>>'{{remote,binding,operation_id}}'
            =v.operation::text
        AND u.account_day=h.account_day AND debit.account_day=h.account_day
        AND debit.held_change>0 AND debit.spent_change=0
        AND u.held_change=-debit.held_change AND u.spent_change=z.consumed
        AND gmi.designated_test_account(p_owner) IS TRUE
        AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE
        AND NOT EXISTS (SELECT FROM gmi.evaluation_leases l
            WHERE l.ticket=p_task AND l.until_at>clock_timestamp())
        AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts other
            WHERE other.operation=v.operation
              AND (other.received IS NULL OR other.ordinal>1))
        AND NOT EXISTS (SELECT FROM gmi.evaluation_positions other
            WHERE other.ticket=p_task AND other.operation<>v.operation)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions WHERE request_id=p_request)
        AND p_proof=jsonb_build_object('ticket',t.ticket,'seal',p.seal,'head',e.head,
            'operation',v.operation,'response',
            encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
            'observation',c.fingerprint,'consumed',z.consumed,'request',v.request,
            'protocol','{PROTOCOL}','product',encode(sha256(p_document),'hex'),
            'decision',p_proof->>'decision','output',p_proof->>'output')
        FOR SHARE OF t,p;
    stamp:=clock_timestamp();
    IF p_expires<=stamp OR p_request=target
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR p_authority<>encode(sha256(convert_to(concat_ws('/',
           'paid-language-recovery-v1',p_request,p_owner,p_task,p_seal,p_release,
           target,p_proof->>'request',p_proof->>'observation',p_proof->>'product',
           p_proof->>'decision',p_proof->>'output',
           to_char(p_expires,'YYYYMMDDHH24MISSUS'),
           encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
       ),'UTF8')),'hex')
    THEN RAISE EXCEPTION 'Expired order review'; END IF;
    INSERT INTO gmi.evaluation_key_orders(ticket,operation,request_id,authority,
        actor,reviewed_at,expires,proof,document)
    VALUES (p_task,target,p_request,p_authority,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
        stamp,p_expires,p_proof,p_document);
    RETURN true;
END
$restore$;
REVOKE ALL ON FUNCTION gmi.{STORE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{STORE} TO gmi_operator_runtime;
"""

_READ = f"""
CREATE FUNCTION gmi.study_key_order(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{_ROUTE.fields})
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $read$
DECLARE
    doc bytea;
BEGIN
{authenticated(_ROUTE)}
    IF p_until IS NULL OR NOT isfinite(p_until) OR p_until>p_expires
       OR p_until<=clock_timestamp()
       OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'No order review'; END IF;
    SELECT o.document INTO STRICT doc
    FROM gmi.evaluation_resolved() x
    JOIN gmi.evaluation_drafts d ON d.ticket=x.ticket AND d.verified12
    JOIN gmi.evaluation_tickets t ON t.ticket=x.ticket AND t.study=p_study
    JOIN gmi.evaluation_packets k ON k.study=t.study
    JOIN gmi.evaluation_drafts previous ON previous.predecessor=d.predecessor
        AND previous.third_op=d.third_op
        AND previous.reviewed AND NOT previous.verified12
    JOIN gmi.evaluation_key_orders o ON o.ticket=previous.ticket
    JOIN gmi.evaluation_tickets root ON root.ticket=x.original
    JOIN gmi.evaluation_plans source ON source.study=root.study
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket
    WHERE x.ticket=p_task AND x.original=p_origin AND x.first_op=p_first
        AND x.second_op=p_second AND x.consent=p_consent AND x.basis=p_basis
        AND x.rights=p_rights AND x.carry=p_carry AND x.expires=p_expires
        AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        AND t.lane=1 AND t.binding=p_bound AND t.stopped IS NULL
        AND t.opens<=clock_timestamp() AND source.seal=p_old AND source.owner_id=p_owner
        AND root.stopped=source.withdrawn AND o.expires>=p_expires
        AND p_until<=least(l.until_at,t.deadline)
        AND o.proof=convert_from(k.packet,'UTF8')::jsonb#>'{{continuation,recovery}}'
        AND o.proof->>'product'=encode(sha256(o.document),'hex')
        {evaluation_retained._REVIEWED};
    IF doc IS NULL OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
       OR p_until<=clock_timestamp()
    THEN RAISE EXCEPTION 'Expired order review'; END IF;
    RETURN doc;
END
$read$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""

ROUTES = _WRITE + _READ
