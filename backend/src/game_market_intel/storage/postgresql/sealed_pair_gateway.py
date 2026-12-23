"""SC149 restricted entry points. No dispatch, source call or original edit."""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import evaluation_draft, evaluation_snapshot
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _ROUTES,
    authenticated,
)
from game_market_intel.storage.postgresql.sealed_pair_history import HISTORY

SEALED = evaluation_draft.RETAIN.replace("study_retain", "study_sealed_pair")
FRAMES = "study_sealed_frames(uuid,uuid,text,text,uuid,text,text,text,boolean)"


def gateway() -> str:
    """One fresh, independent decision under the existing admission lock."""
    return f"""
CREATE FUNCTION gmi.study_sealed_pair(
    p_request uuid,p_owner uuid,p_origin uuid,p_task uuid,p_first uuid,p_second uuid,
    p_old text,p_seal text,p_release text,p_head text,p_basis text,p_rights text,
    p_carry text,p_expires timestamptz,p_previous uuid,p_history text
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $sealed$
DECLARE
    roster gmi.evaluation_rosters%ROWTYPE;
    prior gmi.evaluation_drafts%ROWTYPE;
    wire jsonb; stamp timestamptz; finish timestamptz;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR (SELECT count(DISTINCT x) FROM unnest(ARRAY[p_request,p_owner,p_origin,
            p_task,p_first,p_second,p_previous]) x
            WHERE x<>'00000000-0000-0000-0000-000000000000'::uuid)<>7
       OR (SELECT count(DISTINCT h) FROM unnest(ARRAY[p_old,p_seal,p_head,
            p_basis,p_rights,p_carry,p_history]) h
            WHERE h ~ '^[0-9a-f]{{64}}$' AND h<>repeat('0',64))<>7
       OR p_release IS NULL OR p_release !~ '^[0-9a-f]{{40}}$'
       OR p_expires IS NULL OR NOT isfinite(p_expires)
    THEN RAISE EXCEPTION 'Incomplete case decision'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT r.* INTO STRICT roster FROM gmi.evaluation_plans p
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_mandates m USING(study)
        JOIN gmi.evaluation_decisions d ON d.study=p.study AND d.lane=-1
        WHERE p.owner_id=p_owner AND p.seal=p_seal AND p.withdrawn IS NULL
          AND p.deadline=p_expires AND r.owner_id=p_owner AND r.trial_id=p.trial_id
          AND r.deadline=p.deadline AND r.stopped IS NULL AND m.seal=p.seal
          AND m.trial_id=p.trial_id AND m.owner_id=p_owner AND m.scope=p.scope
          AND m.budget=r.budget AND m.deadline=p.deadline
        FOR UPDATE OF p,r;
    SELECT convert_from(k.packet,'UTF8')::jsonb INTO STRICT wire
        FROM gmi.evaluation_packets k WHERE k.study=roster.study
          AND encode(sha256(k.packet),'hex')=p_seal
          AND k.xmin<>pg_current_xact_id()::xid;
    SELECT d.* INTO STRICT prior FROM gmi.evaluation_drafts d
        JOIN gmi.evaluation_tickets t ON t.ticket=d.ticket
        JOIN gmi.evaluation_resolved() x ON x.ticket=t.ticket
        JOIN gmi.evaluation_tickets earlier ON earlier.ticket=x.original
        JOIN gmi.evaluation_plans a ON a.study=earlier.study
        WHERE d.ticket=p_previous AND d.rechecked19 AND NOT d.sealed_pair
          AND t.stopped IS NOT NULL AND x.original=p_origin
          AND x.first_op=p_first AND x.second_op=p_second AND a.owner_id=p_owner
          AND a.seal=p_old AND a.trial_id=roster.trial_id
          AND earlier.stopped=a.withdrawn FOR UPDATE OF t;
    IF wire->>'deployment' IS DISTINCT FROM p_release
       OR p_task IN (roster.study,roster.trial_id,prior.predecessor,prior.third_op)
       OR p_request IN (roster.study,roster.trial_id,prior.predecessor)
       OR p_request=ANY(roster.samples) OR p_task=ANY(roster.samples)
       OR EXISTS (SELECT FROM gmi.evaluation_decisions d
            WHERE (d.study=roster.study AND d.lane<>-1)
               OR d.request_id IN (p_request,p_task))
       OR EXISTS (SELECT FROM gmi.evaluation_tickets t
            WHERE t.study=roster.study OR t.ticket IN (p_task,p_request))
       OR EXISTS (SELECT FROM gmi.evaluation_source_windows w
            WHERE w.study=roster.study)
       OR EXISTS (SELECT FROM gmi.evaluation_positions v
            WHERE v.operation IN (p_request,p_task))
       OR EXISTS (SELECT FROM gmi.evaluation_holds LEFT JOIN gmi.evaluation_results x
            USING(operation) WHERE x.operation IS NULL)
       OR EXISTS (SELECT FROM gmi.model_queue q WHERE q.operation_id=p_task)
       OR EXISTS (SELECT FROM gmi.evaluation_resolved() x
            WHERE x.consent IN (p_task,p_request) OR x.basis=p_basis
               OR x.rights=p_rights OR x.carry=p_carry)
       OR EXISTS (SELECT FROM gmi.evaluation_drafts d
            WHERE d.predecessor=prior.predecessor AND d.sealed_pair)
       OR p_history IS DISTINCT FROM ({HISTORY})
    THEN RAISE EXCEPTION 'Different or occupied case'; END IF;
    stamp:=clock_timestamp();
    finish:=least(p_expires,roster.opens+
        (wire#>>'{{order,rules,max_seconds}}')::integer*interval '1 second');
    IF stamp<roster.opens OR stamp>=finish
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,roster.trial_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Expired or unavailable case'; END IF;

    -- Both references are born closed. Never create a lane approval, queue
    -- record, admission check, lease, signature, answer or posting for them.
    INSERT INTO gmi.evaluation_tickets(ticket,study,lane,binding,opens,deadline,stopped)
        VALUES(p_task,roster.study,1,p_head,roster.opens,finish,stamp);
    INSERT INTO gmi.evaluation_source_windows(sample,study,owner_id,trial_id,approval,
        target,opens,deadline,activated_at,stopped_at)
        VALUES(roster.samples[1],roster.study,p_owner,roster.trial_id,roster.approval,
            wire#>>'{{order,selections,0,target}}',roster.opens,finish,NULL,stamp);
    INSERT INTO gmi.evaluation_drafts(ticket,predecessor,third_op,history,consent,
        basis,rights,carry,actor,approved,expires,recheck,resumed,revisited,rebound,
        reviewed,verified12,rechecked19,sealed_pair)
        VALUES(p_task,prior.predecessor,prior.third_op,p_history,p_request,p_basis,
            p_rights,p_carry,
            encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
            stamp,p_expires,true,true,true,true,true,true,true,true);
    IF p_basis IS DISTINCT FROM gmi.evaluation_prefix_basis(
            p_owner,roster.trial_id,p_origin,p_task,p_first,p_second)
       OR gmi.evaluation_within(p_owner,roster.study,roster.samples[2],
            1,{charges()[0]}::bigint) IS DISTINCT FROM true
       OR clock_timestamp()>=finish
    THEN RAISE EXCEPTION 'Unconfirmed or unfunded continuation'; END IF;
    RETURN true;
END
$sealed$;
REVOKE ALL ON FUNCTION gmi.{SEALED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{SEALED} TO gmi_operator_runtime;
"""


def reader() -> str:
    """Current authenticated registration, without an executable first queue."""
    guard = authenticated(next(route for route in _ROUTES if route.name == "enter"))
    return f"""
CREATE FUNCTION gmi.study_sealed_frames(
    p_owner uuid,p_study uuid,p_seal text,p_release text,
    p_consent uuid,p_rights text,p_carry text,p_inventory text,p_material boolean
) RETURNS TABLE(section text,lane_no integer,item_no integer,info jsonb,body bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $frames$
DECLARE
    approved text; original_study uuid; previous_ticket uuid; first_ticket uuid;
    confirmed jsonb; expires_at timestamptz;
BEGIN
{guard}
    SELECT old.study,old.ticket,old_roster.approval,t.ticket,x.expires,
        jsonb_build_object('request',x.consent,'owner',p_owner,'origin',x.original,
            'ticket',x.ticket,'operations',jsonb_build_array(x.first_op,x.second_op),
            'old',a.seal,'seal',p_seal,'release',p_release,'head',t.binding,
            'basis',x.basis,'rights',x.rights,'carry',x.carry,'expires',x.expires)
    INTO STRICT original_study,previous_ticket,approved,first_ticket,
        expires_at,confirmed
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_rosters r ON r.study=t.study
    JOIN gmi.evaluation_mandates m ON m.study=t.study
    JOIN gmi.evaluation_resolved() x ON x.ticket=t.ticket
    JOIN gmi.evaluation_tickets root ON root.ticket=x.original
    JOIN gmi.evaluation_plans a ON a.study=root.study
    JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket AND d.sealed_pair
    JOIN gmi.evaluation_drafts src ON src.predecessor=d.predecessor
        AND src.third_op=d.third_op AND src.rechecked19 AND NOT src.sealed_pair
    JOIN gmi.evaluation_tickets old ON old.ticket=src.ticket AND old.lane=1
    JOIN gmi.evaluation_rosters old_roster ON old_roster.study=old.study
    WHERE t.study=p_study AND t.lane=1 AND t.stopped=x.approved
      AND NOT EXISTS (
        SELECT FROM gmi.evaluation_tickets live
        WHERE live.study=p_study AND live.stopped IS NULL
          AND gmi.evaluation_active(p_owner,live.ticket,live.binding)
              IS DISTINCT FROM true)
      AND x.consent=p_consent AND x.rights=p_rights AND x.carry=p_carry
      AND p_inventory=(
        SELECT encode(sha256(convert_to('['||
            string_agg('"'||c.permit::text||'"',',' ORDER BY c.permit)||']',
            'UTF8')),'hex')
        FROM gmi.evaluation_source_calls c WHERE c.sample=old_roster.samples[2]
        HAVING count(*)=8)
      AND r.owner_id=p_owner AND m.owner_id=p_owner AND old_roster.owner_id=p_owner
      AND a.owner_id=p_owner AND r.trial_id=m.trial_id
      AND old_roster.trial_id=m.trial_id
      AND m.seal=p_seal AND m.budget=r.budget AND m.deadline=r.deadline
      AND x.expires=r.deadline AND x.expires>clock_timestamp()
      AND gmi.evaluation_policy_active() IS TRUE;
    IF gmi.evaluation_prefix_count(p_owner,first_ticket) IS DISTINCT FROM 23
    THEN RAISE EXCEPTION 'Unconfirmed case reference'; END IF;
    IF p_material IS FALSE THEN
        RETURN QUERY SELECT 'reference'::text,1,0,confirmed,NULL::bytea;
        RETURN;
    END IF;
    IF p_material IS NULL THEN RAISE EXCEPTION 'Missing read scope'; END IF;
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=original_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.withdrawn=r.stopped AND p.seal=encode(sha256(k.packet),'hex')
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
        WHERE t.ticket=previous_ticket AND t.lane=1 AND t.stopped IS NOT NULL
    ), {evaluation_snapshot.frame_rows(cited=True)}
    IF NOT FOUND OR gmi.evaluation_policy_active() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unavailable sealed frames'; END IF;
{guard}
    IF expires_at<=clock_timestamp() OR EXISTS (
        SELECT FROM gmi.evaluation_tickets live
        WHERE live.study=p_study AND live.stopped IS NULL
          AND gmi.evaluation_active(p_owner,live.ticket,live.binding)
              IS DISTINCT FROM true)
    THEN RAISE EXCEPTION 'Case use expired'; END IF;
    -- Independent new decision, never part of the historical snapshot.
    RETURN QUERY SELECT 'reference'::text,1,0,confirmed,NULL::bytea;
END
$frames$;
REVOKE ALL ON FUNCTION gmi.{FRAMES} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{FRAMES} TO gmi_authenticated_runtime;
"""
