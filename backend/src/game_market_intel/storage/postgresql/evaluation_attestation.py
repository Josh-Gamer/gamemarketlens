"""Immutable independent pre-arm operator confirmation, never a dispatch grant."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

ENDORSE = "study_endorse(uuid,uuid,uuid,text,text,uuid,text,text,text,bytea)"


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_attestations (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_tickets(ticket),
    request uuid UNIQUE NOT NULL CHECK(request<>'00000000-0000-0000-0000-000000000000'),
    prior text NOT NULL UNIQUE REFERENCES gmi.evaluation_entries(head),
    proof text UNIQUE NOT NULL CHECK(proof ~ '^[a-f0-9]{{64}}$'),
    checksum text UNIQUE NOT NULL CHECK(checksum ~ '^[a-f0-9]{{64}}$'),
    pin text UNIQUE NOT NULL CHECK(pin ~ '^[a-f0-9]{{64}}$'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    actor text NOT NULL CHECK(actor ~ '^[a-f0-9]{{64}}$'),
    document bytea NOT NULL CHECK(octet_length(document) BETWEEN 1 AND 524288
        AND encode(sha256(document),'hex')=pin)
);
{_protect("evaluation_attestations")}
"""


def gateway() -> str:
    return f"""
CREATE FUNCTION gmi.study_endorse(
    p_request uuid,p_owner uuid,p_study uuid,p_seal text,p_release text,
    p_task uuid,p_bound text,p_head text,p_pin text,p_document bytea
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $endorse$
DECLARE
    t gmi.evaluation_tickets%ROWTYPE;
    v jsonb; stamp timestamptz; born timestamptz;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR p_document IS NULL OR octet_length(p_document) NOT BETWEEN 1 AND 524288
       OR encode(sha256(p_document),'hex') IS DISTINCT FROM p_pin
       OR p_release IS NULL OR p_release !~ '^[a-f0-9]{{40}}$'
    THEN RAISE EXCEPTION 'Unconfirmed inventory'; END IF;
    v:=convert_from(p_document,'UTF8')::jsonb;
    born:=(v->>'frozen')::timestamptz;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO STRICT t FROM gmi.evaluation_tickets
        WHERE ticket=p_task AND study=p_study AND binding=p_bound FOR UPDATE;
    stamp:=clock_timestamp();
    IF (t.lane>0 AND t.stopped IS NULL AND t.opens<=born AND born<=stamp
        AND stamp<t.deadline AND gmi.evaluation_policy_active() IS TRUE
        AND gmi.designated_test_account(p_owner) IS TRUE
        AND gmi.evaluation_tip(p_task)=p_head
        AND v->>'version'='paired-reviewed-inventory-v2'
        AND v->>'registration'=p_seal AND v->>'ticket'=p_task::text
        AND v#>>'{{review,head}}'=p_head
        AND v->>'approval' ~ '^[a-f0-9]{{64}}$'
        AND EXISTS (SELECT FROM gmi.evaluation_plans p
            JOIN gmi.evaluation_packets k USING(study)
            JOIN gmi.evaluation_rosters r USING(study)
            JOIN gmi.model_queue q ON q.operation_id=p_task AND q.kind='experiment'
            WHERE p.study=p_study AND p.owner_id=p_owner AND p.seal=p_seal
              AND r.stopped IS NULL AND q.owner_user_id=p_owner AND q.state='ready'
              AND p.withdrawn IS NULL AND p.deadline>=t.deadline
              AND p.scope=v#>>'{{review,batch}}'
              AND encode(sha256(k.packet),'hex')=p_seal
              AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release)
        AND EXISTS (SELECT FROM gmi.evaluation_entries
            WHERE ticket=p_task AND head=p_head AND kind='response'
              AND position=3 AND recorded<=born)
        AND EXISTS (SELECT FROM gmi.evaluation_entries
            WHERE ticket=p_task AND kind='collection' AND evidence=v->>'root')
        AND EXISTS (SELECT FROM gmi.evaluation_entries
            WHERE ticket=p_task AND kind='strategy' AND position=2)
        AND (SELECT count(*) FROM gmi.evaluation_positions
            WHERE ticket=p_task)=3
        AND (SELECT count(*) FROM gmi.evaluation_positions
            JOIN gmi.evaluation_results USING(operation)
            WHERE ticket=p_task AND state='answered')=3)
        IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Not the active common draft'; END IF;
    INSERT INTO gmi.evaluation_attestations(
        ticket,request,prior,proof,checksum,pin,approved,actor,document)
    VALUES(p_task,p_request,p_head,v->>'proof',v->>'checksum',p_pin,stamp,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),p_document);
    RETURN true;
END
$endorse$;
REVOKE ALL ON FUNCTION gmi.{ENDORSE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENDORSE} TO gmi_operator_runtime;
"""
