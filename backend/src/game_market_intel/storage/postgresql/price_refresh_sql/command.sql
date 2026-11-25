CREATE FUNCTION gmi.price_refresh_command(who uuid,operation uuid,action text,key_id uuid,turn uuid,payload bytea,result_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $fn$
DECLARE r gmi.price_refresh%ROWTYPE; snap jsonb; h text;
BEGIN
 IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
   OR gmi.password_business_guard(who) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Refresh identity unavailable'; END IF;
 PERFORM user_id FROM gmi.users WHERE user_id=who AND status='active' AND deleted_at IS NULL FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Refresh identity unavailable'; END IF;
 SELECT * INTO STRICT r FROM gmi.price_refresh WHERE op=operation AND owner_id=who FOR UPDATE;
 PERFORM gmi.price_refresh_read(who,operation);
 IF ((action='start' AND r.state='offered') OR (action='dispatch' AND r.state='waiting')) AND (
    NOT EXISTS (SELECT 1 FROM gmi.research_cost_control c WHERE c.singleton=1 AND c.enabled)
    OR NOT EXISTS (SELECT 1 FROM gmi.research_cost_owners o WHERE o.owner_user_id=who AND o.eligible)
    OR NOT EXISTS (SELECT 1 FROM gmi.private_research_members m WHERE m.owner_user_id=who
                      AND gmi.private_research_member(who,m.trial_id))
 ) THEN RAISE EXCEPTION 'Price research admission unavailable'; END IF;
 IF action='start' THEN
   IF key_id IS NULL OR (r.request_key IS NOT NULL AND r.request_key<>key_id) THEN RAISE EXCEPTION 'Refresh key differs'; END IF;
   IF r.request_key IS NOT NULL THEN RETURN false; END IF;
   IF r.state<>'offered' OR r.valid_until<=clock_timestamp() THEN RAISE EXCEPTION 'Refresh grant expired'; END IF;
   UPDATE gmi.price_refresh SET request_key=key_id,session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid,state='waiting' WHERE op=operation;
   RETURN true;
 END IF;
 IF r.request_key IS NULL OR r.request_key IS DISTINCT FROM key_id THEN RAISE EXCEPTION 'Refresh key differs'; END IF;
 IF action='cancel' THEN
   IF r.state<>'waiting' THEN RETURN false; END IF;
   UPDATE gmi.price_refresh SET state='cancelled' WHERE op=operation;
   RETURN true;
 ELSIF action='dispatch' THEN
   IF r.state<>'waiting' THEN RETURN false; END IF;
   IF r.valid_until<=clock_timestamp() OR r.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid OR
      NOT EXISTS(SELECT 1 FROM gmi.source_turns s WHERE s.owner_user_id=who AND s.request_id=turn AND s.operation_id=operation
        AND s.purpose='price_refresh' AND s.provider='itad' AND s.step='primary' AND s.state='running' AND s.lease_until>clock_timestamp()
        AND s.session_id=r.session_id AND s.credential_digest=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'))
      THEN RAISE EXCEPTION 'Refresh source turn unavailable'; END IF;
   UPDATE gmi.price_refresh SET state='sent_unconfirmed',source_turn=turn WHERE op=operation; RETURN true;
 ELSIF action='receive' THEN
   IF payload IS NULL OR octet_length(payload) NOT BETWEEN 1 AND 2097152 OR r.source_turn IS DISTINCT FROM turn OR turn IS NULL THEN
     RAISE EXCEPTION 'Refresh receipt unavailable'; END IF;
   snap:=convert_from(payload,'UTF8')::jsonb; h:=encode(sha256(payload),'hex');
   IF r.state IN ('received','saved') THEN
     IF r.normalized IS DISTINCT FROM payload THEN RAISE EXCEPTION 'Refresh receipt conflict'; END IF;
     RETURN false;
   END IF;
   IF r.state<>'sent_unconfirmed' OR snap->>'version' IS DISTINCT FROM 'itad-history-snapshot-v1'
     OR snap->'request' IS DISTINCT FROM r.request_data OR snap->'use' IS DISTINCT FROM r.use_data
     OR jsonb_typeof(snap->'events') IS DISTINCT FROM 'array' OR jsonb_array_length(snap->'events')>512
     OR jsonb_typeof(snap->'response_bytes') IS DISTINCT FROM 'number'
     OR jsonb_typeof(snap->'response_sha256') IS DISTINCT FROM 'string'
     OR jsonb_typeof(snap->'retrieved_at') IS DISTINCT FROM 'string'
     OR NOT (snap ? 'response_bytes' AND snap ? 'response_sha256' AND snap ? 'retrieved_at')
     OR (snap->>'response_bytes')::int NOT BETWEEN 1 AND 1048576 OR snap->>'response_sha256' !~ '^[a-f0-9]{64}$'
     OR (snap->>'retrieved_at')::timestamptz>clock_timestamp() OR (snap->>'retrieved_at')::timestamptz>=r.valid_until
     OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(snap) k) IS DISTINCT FROM
       ARRAY['coverage','events','request','response_bytes','response_sha256','retrieved_at','use','version']
     THEN RAISE EXCEPTION 'Refresh receipt differs'; END IF;
   UPDATE gmi.price_refresh SET normalized=payload,snapshot_hash=h,state='received' WHERE op=operation; RETURN true;
 ELSIF action='save' THEN
   IF result_digest IS NULL OR result_digest !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'Refresh result unavailable'; END IF;
   IF r.state='saved' AND r.result_hash=result_digest THEN RETURN false; END IF;
   IF r.state<>'received' THEN RAISE EXCEPTION 'Refresh result unavailable'; END IF;
   UPDATE gmi.price_refresh SET result_hash=result_digest,state='saved' WHERE op=operation; RETURN true;
 END IF;
 RAISE EXCEPTION 'Unsupported refresh action';
END;$fn$;
