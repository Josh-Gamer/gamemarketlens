"""Inactive, owner-bound sealing of terminal commercial phase journals.

The publisher independently rereads every immutable call and its quota outcome.
No caller-built material, computed property or successful HTTP status is proof.
No installer or runtime grant is added; the checkpoint handoff remains separate.
"""

from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as inputs,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed reviewed SQL; preserve the existing execution guard's lock ordering.
# ruff: noqa: E501

READ_SIGNATURE = "read_gamalytic_phase_result_internal(uuid,uuid,text,text)"
PUBLISH_SIGNATURE = "publish_automatic_gamalytic_phase(uuid,uuid,bytea)"
EXPIRED_CAPTURE_SIGNATURE = "capture_expired_gamalytic_input(uuid,uuid,text,text)"
EXPIRED_BIND_SIGNATURE = "require_expired_gamalytic_phase(uuid,uuid,bytea)"
EXPIRE_SIGNATURE = "expire_automatic_gamalytic_phase(uuid,uuid,text,text)"
EXPIRED_INVENTORY_SIGNATURE = "require_expired_gamalytic_inventory(uuid,uuid,bytea)"
UNSTARTED_SIGNATURE = "seal_unstarted_gamalytic_phase(uuid,uuid,bytea)"
FUNCTION_SIGNATURES = (
    READ_SIGNATURE,
    EXPIRED_CAPTURE_SIGNATURE,
    EXPIRED_INVENTORY_SIGNATURE,
    EXPIRED_BIND_SIGNATURE,
    PUBLISH_SIGNATURE,
    EXPIRE_SIGNATURE,
    UNSTARTED_SIGNATURE,
)

# Keep every current account/session/fence/fee/policy/custody check. Only this
# restricted read-only entry requires an expired source phase instead of a live
# one; the enclosing product deadline must still be live. It cannot register,
# dispatch, renew or publish a supplier call.
EXPIRED_CAPTURE = replace_once(
    replace_once(
        inputs.CAPTURE,
        "CREATE FUNCTION gmi.capture_automatic_gamalytic_input(",
        "CREATE FUNCTION gmi.capture_expired_gamalytic_input(",
    ),
    "AND (v.checkpoint#>>'{current,deadline_at}')::timestamptz>stamp",
    "AND (v.checkpoint#>>'{current,deadline_at}')::timestamptz<=stamp",
)

# Shared derivation retains the actual current guard before using original clocks.
_EXPIRED_SCOPE = """
DECLARE supplied jsonb; snapshot jsonb; expected jsonb; checkpoint jsonb;
    saved jsonb; operations jsonb; calls jsonb; phase_name text; began timestamptz;
    item gmi.gamalytic_collection_phases%ROWTYPE;
BEGIN
    calls:=gmi.gamalytic_phase_calls_internal(p_content);
    supplied:=convert_from(p_content,'UTF8')::jsonb;
    phase_name:=supplied#>>'{preview,phase,phase}';
    IF supplied->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR supplied->>'attempt_id' IS DISTINCT FROM p_attempt::text
    THEN RAISE EXCEPTION 'Expired commercial owner differs.'; END IF;
    snapshot:=gmi.capture_expired_gamalytic_input(
        p_owner,p_attempt,supplied->>'execution_sha256',phase_name);
    checkpoint:=convert_from(decode(snapshot->>'checkpoint','hex'),'UTF8')::jsonb;
    began:=(checkpoint#>>'{current,started_at}')::timestamptz;
    -- Reconstruct the immutable inventory at its original start, not a new
    -- execution permission. The capture above checks actual current authority.
    IF phase_name='commercial_target' THEN
        expected:=gmi.derive_automatic_gamalytic_target(
            snapshot,(supplied#>>'{preview,operation_id}')::uuid,began);
    ELSE
        saved:=gmi.read_automatic_news_input(p_owner,p_attempt,supplied->>'execution_sha256');
        IF saved->'execution' IS DISTINCT FROM snapshot->'execution'
           OR saved->'attempt' IS DISTINCT FROM snapshot->'attempt'
        THEN RAISE EXCEPTION 'Expired commercial comparison custody changed.'; END IF;
        SELECT COALESCE(jsonb_object_agg(c#>>'{request,subject_id}',c->'operation_id'),'{}'::jsonb)
            INTO operations FROM jsonb_array_elements(calls) c;
        expected:=gmi.derive_automatic_gamalytic_comparisons(saved,checkpoint,
            (supplied#>>'{preview,operation_id}')::uuid,operations,began);
    END IF;
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(expected,0)
       OR NOT EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_control c
            JOIN gmi.gamalytic_allowance_policies p ON p.revision=c.revision
            JOIN gmi.automatic_research_plans e ON e.owner_user_id=p_owner AND e.attempt_id=p_attempt
            WHERE c.singleton=1 AND p.policy->'enabled'='true'::jsonb
                AND p.sha256=e.plan#>>'{policy,gamalytic,supplier_allowance_sha256}')
    THEN RAISE EXCEPTION 'Expired commercial current inventory differs.'; END IF;
"""

EXPIRED_INVENTORY = (
    """
CREATE FUNCTION gmi.require_expired_gamalytic_inventory(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_expired_inventory$
"""
    + _EXPIRED_SCOPE
    + """
    RETURN true;
END;
$gamalytic_expired_inventory$;
"""
)

EXPIRED_BIND = (
    """
CREATE FUNCTION gmi.require_expired_gamalytic_phase(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_expired_binding$
"""
    + _EXPIRED_SCOPE
    + """
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=phase_name FOR UPDATE;
    IF item.operation_id IS NULL OR item.content IS DISTINCT FROM p_content
       OR item.sha256 IS DISTINCT FROM encode(sha256(p_content),'hex')
       OR item.binding IS DISTINCT FROM supplied OR item.registered_at<began
    THEN RAISE EXCEPTION 'Expired commercial phase was not registered.'; END IF;
    IF item.registered_at>=(checkpoint#>>'{current,deadline_at}')::timestamptz THEN
        -- Late custody exists only as an atomic, sealed never-started omission.
        -- No retrospectively dated registration or fresh dispatch is allowed.
        IF item.result_content IS NULL OR item.published_at IS DISTINCT FROM item.registered_at
           OR item.result_sha256 IS DISTINCT FROM encode(sha256(item.result_content),'hex')
           OR item.result_content IS DISTINCT FROM gmi.news_binding_canonical(
                jsonb_build_object('version','gamalytic-phase-result-v3','binding',supplied,
                    'records','[]'::jsonb,'completed_at',gmi.news_binding_time(item.published_at)),0)
           OR EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records r
                JOIN jsonb_array_elements(calls) c ON r.operation_id=(c->>'operation_id')::uuid)
           OR EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_requests q
                JOIN jsonb_array_elements(calls) c ON q.operation_id=(c->>'operation_id')::uuid)
        THEN RAISE EXCEPTION 'Late commercial custody has no empty expiry seal.'; END IF;
    END IF;
    RETURN true;
END;
$gamalytic_expired_binding$;
"""
)

DDL = """
ALTER TABLE gmi.gamalytic_collection_phases
    ADD COLUMN result_content bytea,
    ADD COLUMN result_sha256 text,
    ADD COLUMN published_at timestamptz,
    ADD CONSTRAINT gamalytic_phase_result_seal CHECK(
        (result_content IS NULL AND result_sha256 IS NULL AND published_at IS NULL)
        OR (result_content IS NOT NULL AND result_sha256 IS NOT NULL AND published_at IS NOT NULL
            AND isfinite(published_at) AND published_at>=registered_at
            AND octet_length(result_content) BETWEEN 1 AND 524288
            AND result_sha256=encode(sha256(result_content),'hex')
            AND convert_from(result_content,'UTF8')::jsonb->'binding' IS NOT DISTINCT FROM binding));
"""

READ = """
CREATE FUNCTION gmi.read_gamalytic_phase_result_internal(
    p_owner uuid,p_attempt uuid,p_phase text,p_binding text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_result_read$
DECLARE item gmi.gamalytic_collection_phases%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_phase IS NULL OR p_binding IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_phase NOT IN('commercial_target','commercial_comparisons')
       OR p_binding !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Commercial result owner unavailable.'; END IF;
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=p_phase AND sha256=p_binding;
    IF item.operation_id IS NULL OR item.sha256 IS DISTINCT FROM encode(sha256(item.content),'hex')
       OR (item.result_content IS NOT NULL AND (
            item.result_sha256 IS DISTINCT FROM encode(sha256(item.result_content),'hex')
            OR convert_from(item.result_content,'UTF8')::jsonb->'binding' IS DISTINCT FROM item.binding))
    THEN RAISE EXCEPTION 'Commercial result custody unavailable.'; END IF;
    -- NULL is an explicit unsealed phase, never an empty or successful result.
    -- Historical reading does not renew execution or source permission.
    RETURN item.result_content;
END;
$gamalytic_result_read$;
"""

PUBLISH = """
CREATE FUNCTION gmi.publish_automatic_gamalytic_phase(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_result_publish$
DECLARE value jsonb; binding jsonb; bound bytea; calls jsonb; call jsonb; record jsonb;
    records jsonb:='[]'; quota jsonb; field text; phase_name text; item gmi.gamalytic_collection_phases%ROWTYPE;
    completed timestamptz; started timestamptz; deadline timestamptz; stamp timestamptz;
    job gmi.product_jobs%ROWTYPE; unknown_count integer:=0; expired boolean;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_content IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR octet_length(p_content) NOT BETWEEN 1 AND 524288
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Commercial result publication unavailable.'; END IF;
    value:=convert_from(p_content,'UTF8')::jsonb; binding:=value->'binding';
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR NOT value ?& ARRAY['version','binding','records','completed_at']
       OR value-ARRAY['version','binding','records','completed_at']<>'{}'::jsonb
       OR COALESCE(value->>'version','') NOT IN(
            'gamalytic-phase-result-v1','gamalytic-phase-result-v2','gamalytic-phase-result-v3')
       OR jsonb_typeof(binding) IS DISTINCT FROM 'object'
       OR jsonb_typeof(value->'records') IS DISTINCT FROM 'array'
       OR jsonb_array_length(value->'records')>5
       OR jsonb_typeof(value->'completed_at') IS DISTINCT FROM 'string'
       OR binding->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR binding->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR p_content IS DISTINCT FROM gmi.news_binding_canonical(value,0)
    THEN RAISE EXCEPTION 'Commercial result shape differs.'; END IF;
    bound:=gmi.news_binding_canonical(binding,0);
    calls:=gmi.gamalytic_phase_calls_internal(bound);
    phase_name:=binding#>>'{preview,phase,phase}';
    expired:=value->>'version'='gamalytic-phase-result-v3';
    IF expired THEN
        IF gmi.require_expired_gamalytic_phase(p_owner,p_attempt,bound) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Commercial phase expiry unavailable.'; END IF;
    ELSIF phase_name='commercial_target' THEN
        bound:=gmi.bind_automatic_gamalytic_target(p_owner,p_attempt,bound);
    ELSIF phase_name='commercial_comparisons' THEN
        bound:=gmi.bind_automatic_gamalytic_comparisons(p_owner,p_attempt,bound);
    ELSE RAISE EXCEPTION 'Commercial result phase unavailable.';
    END IF;
    -- Current binding rederives saved inputs and acquires policy/fee/owner/job
    -- authority first. Recovered omissions retain their uncertain journals.
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_attempt;
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND gamalytic_collection_phases.phase=phase_name
        FOR UPDATE;
    IF item.operation_id IS NULL OR item.content IS DISTINCT FROM bound
    THEN RAISE EXCEPTION 'Commercial result inventory differs.'; END IF;
    stamp:=clock_timestamp(); completed:=(value->>'completed_at')::timestamptz;
    started:=(binding#>>'{preview,phase,started_at}')::timestamptz;
    deadline:=(binding#>>'{preview,phase,deadline_at}')::timestamptz;
    IF completed IS NULL OR NOT isfinite(completed) OR completed<started
       OR completed>stamp OR job.execution_deadline IS NULL
       OR stamp>=job.execution_deadline OR completed>=job.execution_deadline
       OR (expired AND (completed<deadline OR stamp<deadline))
       OR (NOT expired AND (completed>=deadline OR stamp>=deadline))
       OR value->>'completed_at' IS DISTINCT FROM gmi.news_binding_time(completed)
    THEN RAISE EXCEPTION 'Commercial result completion clock differs.'; END IF;
    FOR call IN SELECT jsonb_array_elements(calls) LOOP
        -- The current job lock excludes registration/dispatch races. Absence
        -- means neither a journal nor a quota reservation exists, never that a
        -- caller omitted a stored outcome. Half-present custody must fail.
        IF expired AND NOT EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records
                WHERE operation_id=(call->>'operation_id')::uuid)
           AND NOT EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_requests
                WHERE operation_id=(call->>'operation_id')::uuid)
        THEN CONTINUE; END IF;
        record:=gmi.read_gamalytic_collection_internal(
            p_owner,(call->>'operation_id')::uuid,encode(sha256(gmi.news_binding_canonical(call,0)),'hex'));
        IF record->'binding' IS DISTINCT FROM call
           OR record#>>'{receipt,state}' NOT IN('settled','released','dispatched')
           OR record#>>'{receipt,state}' IS NULL
           OR (record#>>'{receipt,updated_at}')::timestamptz<started
           OR (record#>>'{receipt,updated_at}')::timestamptz>completed
           OR (record#>>'{receipt,state}'='settled' AND record#>>'{allowance,state}' IS DISTINCT FROM 'finished')
           OR (record#>>'{receipt,state}'='released' AND (
                record#>>'{allowance,state}' IS NULL OR record#>>'{allowance,state}' NOT IN('released','denied')))
        THEN RAISE EXCEPTION 'Commercial result has an unfinished or mismatched call.'; END IF;
        IF record#>>'{receipt,state}'='dispatched' THEN
            -- Never settle/release the unknown request. Only a new claimant
            -- may omit an included-price call from the previous execution.
            IF value->>'version' NOT IN('gamalytic-phase-result-v2','gamalytic-phase-result-v3')
               OR job.request_id IS NULL OR job.fence<=1 OR job.claimed_at IS NULL
               OR (record#>>'{receipt,updated_at}')::timestamptz>=job.claimed_at
               OR record#>>'{allowance,state}' IS DISTINCT FROM 'dispatched'
               OR record#>'{receipt,spent_usd_nano}' IS DISTINCT FROM 'null'::jsonb
               OR record#>'{receipt,observation}' IS DISTINCT FROM 'null'::jsonb
               OR record#>'{receipt,outcome}' IS DISTINCT FROM 'null'::jsonb
               OR record->'snapshot' IS DISTINCT FROM 'null'::jsonb
               OR call->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
            THEN RAISE EXCEPTION 'Commercial omission has no verified takeover.'; END IF;
            unknown_count:=unknown_count+1;
        END IF;
        -- Normalize actual SQL timestamps to the exact persisted model format.
        -- No calculated property is assumed to exist in the stored JSON.
        record:=jsonb_set(record,'{receipt,updated_at}',
            to_jsonb(gmi.news_binding_time((record#>>'{receipt,updated_at}')::timestamptz)));
        quota:=record->'allowance';
        FOREACH field IN ARRAY ARRAY['created_at','updated_at','dispatched_at','closed_at'] LOOP
            IF quota->field<>'null'::jsonb THEN
                quota:=jsonb_set(quota,ARRAY[field],to_jsonb(gmi.news_binding_time((quota->>field)::timestamptz)));
            END IF;
        END LOOP;
        record:=jsonb_set(record,'{allowance}',quota);
        records:=records||jsonb_build_array(record);
    END LOOP;
    IF value->'records' IS DISTINCT FROM records
       OR (NOT expired AND (value->>'version'='gamalytic-phase-result-v2') IS DISTINCT FROM (unknown_count>0))
    THEN RAISE EXCEPTION 'Commercial result differs from stored journals.'; END IF;
    IF item.result_content IS NOT NULL THEN
        IF item.result_content IS DISTINCT FROM p_content
        THEN RAISE EXCEPTION 'Commercial result is immutable.'; END IF;
        RETURN item.result_content;
    END IF;
    UPDATE gmi.gamalytic_collection_phases
        SET result_content=p_content,result_sha256=encode(sha256(p_content),'hex'),published_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND gamalytic_collection_phases.phase=phase_name;
    RETURN gmi.read_gamalytic_phase_result_internal(p_owner,p_attempt,phase_name,encode(sha256(bound),'hex'));
END;
$gamalytic_result_publish$;
"""


EXPIRE = """
CREATE FUNCTION gmi.expire_automatic_gamalytic_phase(
    p_owner uuid,p_attempt uuid,p_execution text,p_phase text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_expire$
DECLARE item gmi.gamalytic_collection_phases%ROWTYPE; call jsonb; record jsonb;
    records jsonb:='[]'; quota jsonb; field text; value jsonb; content bytea;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_execution IS NULL OR p_phase IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_execution !~ '^[0-9a-f]{64}$'
       OR p_phase NOT IN('commercial_target','commercial_comparisons')
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Commercial expiry context unavailable.'; END IF;
    PERFORM gmi.capture_expired_gamalytic_input(p_owner,p_attempt,p_execution,p_phase);
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=p_phase;
    -- Explicit absence after current guards; it is not a sealed omission.
    IF item.operation_id IS NULL THEN RETURN NULL; END IF;
    IF item.binding->>'execution_sha256' IS DISTINCT FROM p_execution
       OR gmi.require_expired_gamalytic_phase(p_owner,p_attempt,item.content) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Commercial expiry custody unavailable.'; END IF;
    -- Reread after the guard acquired the job/phase locks. Another claimant may
    -- have sealed between the first lookup and those locks; never rebuild it.
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=p_phase;
    -- Existing results are immutable; no source/model work happens here.
    IF item.result_content IS NOT NULL THEN
        RETURN gmi.read_gamalytic_phase_result_internal(p_owner,p_attempt,p_phase,item.sha256);
    END IF;
    FOR call IN SELECT jsonb_array_elements(gmi.gamalytic_phase_calls_internal(item.content)) LOOP
        IF NOT EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records
                WHERE operation_id=(call->>'operation_id')::uuid)
           AND NOT EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_requests
                WHERE operation_id=(call->>'operation_id')::uuid)
        THEN CONTINUE; END IF;
        record:=gmi.read_gamalytic_collection_internal(
            p_owner,(call->>'operation_id')::uuid,encode(sha256(gmi.news_binding_canonical(call,0)),'hex'));
        IF record#>>'{receipt,state}'='reserved' THEN
            -- Only known unsent reservations can release. Dispatched/returned
            -- states never become zero cost, a refund or a new source request.
            record:=gmi.automatic_gamalytic_collection_command(
                p_owner,(call->>'operation_id')::uuid,record#>>'{receipt,binding_sha256}',
                (record->>'revision')::integer,'release',
                gmi.news_binding_canonical('{"reason":"source_wait_expired"}'::jsonb,0));
        END IF;
        record:=jsonb_set(record,'{receipt,updated_at}',
            to_jsonb(gmi.news_binding_time((record#>>'{receipt,updated_at}')::timestamptz)));
        quota:=record->'allowance';
        FOREACH field IN ARRAY ARRAY['created_at','updated_at','dispatched_at','closed_at'] LOOP
            IF quota->field<>'null'::jsonb THEN
                quota:=jsonb_set(quota,ARRAY[field],to_jsonb(gmi.news_binding_time((quota->>field)::timestamptz)));
            END IF;
        END LOOP;
        records:=records||jsonb_build_array(jsonb_set(record,'{allowance}',quota));
    END LOOP;
    value:=jsonb_build_object('version','gamalytic-phase-result-v3','binding',item.binding,
        'records',records,'completed_at',gmi.news_binding_time(clock_timestamp()));
    content:=gmi.news_binding_canonical(value,0);
    -- Publication independently rereads every journal and rejects returned,
    -- same-claim unknown, partial custody or any changed current protection.
    RETURN gmi.publish_automatic_gamalytic_phase(p_owner,p_attempt,content);
END;
$gamalytic_expire$;
"""


UNSTARTED = """
CREATE FUNCTION gmi.seal_unstarted_gamalytic_phase(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_unstarted$
DECLARE binding jsonb; phase_name text; value jsonb; content bytea; stamp timestamptz;
    item gmi.gamalytic_collection_phases%ROWTYPE; job gmi.product_jobs%ROWTYPE; cp jsonb;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR gmi.require_expired_gamalytic_inventory(p_owner,p_attempt,p_content) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unstarted commercial expiry unavailable.'; END IF;
    -- The inventory guard holds current policy/fee/owner/job authority. All
    -- source registration/dispatch paths serialize on this same owned job.
    binding:=convert_from(p_content,'UTF8')::jsonb;
    phase_name:=binding#>>'{preview,phase,phase}';
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_attempt;
    SELECT * INTO item FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=phase_name FOR UPDATE;
    IF item.operation_id IS NOT NULL THEN
        IF item.content IS DISTINCT FROM p_content
        THEN RAISE EXCEPTION 'Commercial expiry inventory changed.'; END IF;
        -- A concurrent valid seal is reused; existing journals use their own
        -- finalizer. Never reinterpret an uncertain dispatch as never started.
        RETURN gmi.expire_automatic_gamalytic_phase(
            p_owner,p_attempt,binding->>'execution_sha256',phase_name);
    END IF;
    cp:=convert_from(job.execution_checkpoint_content,'UTF8')::jsonb;
    IF gmi.product_job_commercial_calls_ready(job,cp) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unregistered commercial phase has orphan journals.'; END IF;
    stamp:=clock_timestamp();
    IF stamp>=job.execution_deadline OR stamp>=job.lease_expires_at
       OR stamp>=job.session_deadline
       OR stamp<(binding#>>'{preview,phase,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Unstarted commercial expiry clock differs.'; END IF;
    value:=jsonb_build_object('version','gamalytic-phase-result-v3','binding',binding,
        'records','[]'::jsonb,'completed_at',gmi.news_binding_time(stamp));
    content:=gmi.news_binding_canonical(value,0);
    -- Creation and seal are atomic at the actual current timestamp. This is
    -- evidence of a missed phase, never a historical registration or dispatch.
    INSERT INTO gmi.gamalytic_collection_phases(
        owner_user_id,attempt_id,phase,operation_id,content,sha256,binding,registered_at,
        result_content,result_sha256,published_at)
    VALUES(p_owner,p_attempt,phase_name,(binding#>>'{preview,operation_id}')::uuid,
        p_content,encode(sha256(p_content),'hex'),binding,stamp,
        content,encode(sha256(content),'hex'),stamp);
    IF gmi.require_expired_gamalytic_phase(p_owner,p_attempt,p_content) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unstarted commercial expiry seal differs.'; END IF;
    RETURN gmi.read_gamalytic_phase_result_internal(
        p_owner,p_attempt,phase_name,encode(sha256(p_content),'hex'));
END;
$gamalytic_unstarted$;
"""


def security_statements() -> tuple[str, ...]:
    return (
        "GRANT UPDATE(result_content,result_sha256,published_at) "
        "ON gmi.gamalytic_collection_phases TO gmi_auth_function_owner",
        *(f"REVOKE ALL ON FUNCTION gmi.{s} FROM PUBLIC" for s in FUNCTION_SIGNATURES),
    )
