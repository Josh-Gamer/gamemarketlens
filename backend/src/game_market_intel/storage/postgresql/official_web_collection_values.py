"""Private official-web journal validation; not a source or budget permit.

The typed repository also validates the complete bounded projection. These SQL
checks protect the immutable binding, event chronology and independent ledgers.
No runtime route or migration installs these helpers yet.
"""
# Fixed SQL, independently exercised in a networkless PostgreSQL fixture.
# ruff: noqa: E501

VALIDATE_SIGNATURE = "validate_official_web_journal_internal(jsonb)"
VALIDATE = """
CREATE FUNCTION gmi.validate_official_web_journal_internal(v jsonb)
RETURNS void LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_validate$
DECLARE b jsonb:=v->'binding'; q jsonb:=b->'supplier_quote';
    s text:=v->>'state'; sent boolean; n integer:=1; cap integer;
    created timestamptz; deadline timestamptz; updated timestamptz;
    dispatched timestamptz; completed timestamptz; t timestamptz;
    e jsonb; k text; status integer; expected text;
BEGIN
    IF jsonb_typeof(v) IS DISTINCT FROM 'object'
       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
          IS DISTINCT FROM ARRAY['binding','completed_at','credits','dispatched_at','failure',
            'money','observation','release_reason','revision','snapshot','state','updated_at','version']
       OR v->>'version' IS DISTINCT FROM 'official-web-collection-record-v1'
       OR b->>'version' IS DISTINCT FROM 'official-web-collection-binding-v1'
       OR s IS NULL OR s NOT IN('reserved','dispatched','returned','finished','released')
       OR octet_length(gmi.news_binding_canonical(b,0)) NOT BETWEEN 1 AND 32768
    THEN RAISE EXCEPTION 'Web journal shape unavailable.'; END IF;
    FOREACH k IN ARRAY ARRAY['owner_user_id','attempt_id','operation_id','session_id','worker_id'] LOOP
        IF (b->>k)::uuid IS NULL OR (b->>k)::uuid='00000000-0000-0000-0000-000000000000'
        THEN RAISE EXCEPTION 'Web binding identity unavailable.'; END IF;
    END LOOP;
    FOREACH k IN ARRAY ARRAY['request_sha256','parent_execution_sha256','policy_sha256'] LOOP
        IF COALESCE(b->>k,'') !~ '^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Web binding fingerprint unavailable.'; END IF;
    END LOOP;
    IF (b->>'fence')::bigint IS NULL OR (b->>'fence')::bigint<1
       OR q->>'supplier' IS DISTINCT FROM 'tavily'
       OR q->>'maximum_requests' IS DISTINCT FROM '1'
       OR q->>'maximum_credits' IS DISTINCT FROM '1'
       OR q->>'currency' IS DISTINCT FROM 'USD' OR q->>'unit' IS DISTINCT FROM 'usd_nano'
       OR (q->>'reserve_usd_nano')::bigint IS NULL
       OR (q->>'reserve_usd_nano')::bigint NOT BETWEEN 0 AND 9000000000000000
       OR q->>'charge_basis' IS NULL
       OR q->>'charge_basis' NOT IN('bounded-incremental-charge','verified-included-charge')
       OR ((q->>'reserve_usd_nano')::bigint=0)<>(q->>'charge_basis'='verified-included-charge')
    THEN RAISE EXCEPTION 'Web supplier quote unavailable.'; END IF;
    created:=(b->>'created_at')::timestamptz; deadline:=(b->>'deadline_at')::timestamptz;
    updated:=(v->>'updated_at')::timestamptz;
    dispatched:=(v->>'dispatched_at')::timestamptz; completed:=(v->>'completed_at')::timestamptz;
    IF created IS NULL OR deadline IS NULL OR updated IS NULL
       OR NOT isfinite(created) OR NOT isfinite(deadline) OR NOT isfinite(updated)
       OR created>=deadline OR updated<created
    THEN RAISE EXCEPTION 'Web journal clock unavailable.'; END IF;
    sent:=s NOT IN('reserved','released');
    IF sent<>(dispatched IS NOT NULL)
       OR (s='released')<>(v->>'release_reason' IS NOT NULL)
       OR (s IN('finished','released'))<>(completed IS NOT NULL)
       OR (s='finished')<>((v->>'snapshot' IS NOT NULL) OR (v->>'failure' IS NOT NULL))
       OR (v->>'snapshot' IS NOT NULL AND v->>'failure' IS NOT NULL)
       OR (s IN('reserved','released','dispatched') AND v->>'observation' IS NOT NULL)
       OR (s='returned' AND v->>'observation' IS NULL)
       OR (NOT sent AND (v->>'money' IS NOT NULL OR v->>'credits' IS NOT NULL))
       OR (dispatched IS NOT NULL AND (NOT isfinite(dispatched) OR dispatched<created OR dispatched>=deadline OR dispatched>updated))
       OR (completed IS NOT NULL AND (NOT isfinite(completed) OR completed<COALESCE(dispatched,created) OR completed>updated))
       OR (s='released' AND v->>'release_reason' NOT IN('source_queue_busy','source_wait_expired','cancelled_before_dispatch'))
    THEN RAISE EXCEPTION 'Web journal chronology differs.'; END IF;
    IF dispatched IS NOT NULL THEN n:=n+1; END IF;
    IF completed IS NOT NULL THEN n:=n+1; END IF;
    IF v->>'observation' IS NOT NULL THEN n:=n+1; END IF;
    IF v->>'money' IS NOT NULL THEN n:=n+1; END IF;
    IF v->>'credits' IS NOT NULL THEN n:=n+1; END IF;
    IF v->>'revision' IS DISTINCT FROM n::text
    THEN RAISE EXCEPTION 'Web journal revision differs from events.'; END IF;
    IF b#>>'{request,version}' IS NULL OR b#>>'{request,version}' NOT IN('official-web-search-v1','official-web-extract-v1')
    THEN RAISE EXCEPTION 'Web request version unavailable.'; END IF;
    cap:=CASE WHEN b#>>'{request,version}'='official-web-search-v1' THEN 262144 ELSE 1048576 END;
    IF v->>'observation' IS NOT NULL THEN
        e:=v->'observation'; status:=(e->>'status_code')::integer;
        IF status IS NULL OR status NOT BETWEEN 100 AND 599
           OR (e->>'received_bytes')::integer IS NULL OR (e->>'received_bytes')::integer NOT BETWEEN 0 AND cap+8192
           OR jsonb_typeof(e->'body_complete') IS DISTINCT FROM 'boolean'
           OR (e->>'elapsed_ms')::integer IS NULL OR (e->>'elapsed_ms')::integer NOT BETWEEN 0 AND 300000
        THEN RAISE EXCEPTION 'Web observation unavailable.'; END IF;
        IF e ? 'version' THEN
            IF e->>'version' IS DISTINCT FROM 'official-web-response-observation-v2'
               OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(e) key)
                  IS DISTINCT FROM ARRAY['body_complete','elapsed_ms','receipt','received_bytes','status_code','version']
               OR status<>200 OR e->>'body_complete' IS DISTINCT FROM 'true'
               OR jsonb_typeof(e->'receipt') IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Web response receipt unavailable.'; END IF;
            e:=e->'receipt';
            IF (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(e) key)
                  IS DISTINCT FROM ARRAY['request_id','request_id_status','response_bytes','response_sha256','usage']
               OR COALESCE(e->>'response_sha256','') !~ '^[0-9a-f]{64}$'
               OR jsonb_typeof(e->'response_bytes') IS DISTINCT FROM 'number'
               OR (e->>'response_bytes')::integer NOT BETWEEN 1 AND cap
               OR e->>'response_bytes' IS DISTINCT FROM v#>>'{observation,received_bytes}'
               OR e->>'request_id_status' IS NULL
               OR e->>'request_id_status' NOT IN('reported','not_reported','invalid')
               OR (e->>'request_id_status'='reported')<>(e->>'request_id' IS NOT NULL)
               OR (e->>'request_id' IS NOT NULL AND (
                   jsonb_typeof(e->'request_id') IS DISTINCT FROM 'string'
                   OR e->>'request_id' !~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$'))
               OR jsonb_typeof(e->'usage') IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Web response correlation differs.'; END IF;
            e:=e->'usage';
            IF (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(e) key)
                  IS DISTINCT FROM ARRAY['cost_settled','reported_credits','status']
               OR e->'cost_settled' IS DISTINCT FROM 'false'::jsonb
               OR e->>'status' IS NULL OR e->>'status' NOT IN('reported','not_reported','invalid')
               OR (e->>'status'='reported')<>(e->>'reported_credits' IS NOT NULL)
               OR (e->>'reported_credits' IS NOT NULL AND (
                   jsonb_typeof(e->'reported_credits') IS DISTINCT FROM 'string'
                   OR (e->>'reported_credits')::numeric NOT BETWEEN 0 AND 1000))
            THEN RAISE EXCEPTION 'Observed web usage is not a settlement.'; END IF;
        ELSIF (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(e) key)
                  IS DISTINCT FROM ARRAY['body_complete','elapsed_ms','received_bytes','status_code']
        THEN RAISE EXCEPTION 'Legacy web observation shape differs.'; END IF;
    END IF;
    IF v->>'snapshot' IS NOT NULL THEN
        e:=v->'snapshot'; t:=(e->>'retrieved_at')::timestamptz;
        IF status IS DISTINCT FROM 200 OR v#>>'{observation,body_complete}' IS DISTINCT FROM 'true'
           OR e->'request' IS DISTINCT FROM b->'request'
           OR e->>'response_bytes' IS DISTINCT FROM v#>>'{observation,received_bytes}'
           OR (e->>'response_bytes')::integer NOT BETWEEN 1 AND cap
           OR ((v->'observation') ? 'version' AND (
               e->>'response_sha256' IS DISTINCT FROM v#>>'{observation,receipt,response_sha256}'
               OR e->'usage' IS DISTINCT FROM v#>'{observation,receipt,usage}'))
           OR t IS NULL OR NOT isfinite(t) OR t<dispatched OR t>completed OR completed>=deadline
        THEN RAISE EXCEPTION 'Web projection differs from its response.'; END IF;
    END IF;
    IF v->>'failure' IS NOT NULL THEN
        expected:=CASE WHEN status IN(400,422) THEN 'web_request_rejected'
            WHEN status IN(401,403) THEN 'web_permission'
            WHEN status IN(429,434) THEN 'web_rate_limited'
            WHEN status IN(432,433) THEN 'web_allowance'
            WHEN status>=500 THEN 'web_upstream'
            WHEN status IS NOT NULL AND status<>200 THEN 'web_response_invalid' END;
        IF (expected IS NOT NULL AND v->>'failure'<>expected)
           OR (expected IS NULL AND v->>'failure' NOT IN('web_timeout','web_upstream','web_response_invalid'))
           OR (status IS NULL AND v->>'failure'='web_response_invalid')
        THEN RAISE EXCEPTION 'Web failure differs from its response.'; END IF;
    END IF;
    FOREACH k IN ARRAY ARRAY['money','credits'] LOOP
        e:=v->k;
        IF e<>'null'::jsonb THEN
            t:=(e->>'verified_at')::timestamptz;
            IF jsonb_typeof(e) IS DISTINCT FROM 'object'
               OR e->>'binding_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(b,0)),'hex')
               OR COALESCE(e->>'evidence_sha256','') !~ '^[0-9a-f]{64}$'
               OR t IS NULL OR NOT isfinite(t) OR t<dispatched OR t>updated
               OR (k='money' AND ((e->>'actual_usd_nano')::bigint IS NULL OR (e->>'actual_usd_nano')::bigint NOT BETWEEN 0 AND 9000000000000000))
               OR (k='credits' AND ((e->>'charged_credits')::numeric IS NULL OR (e->>'charged_credits')::numeric NOT BETWEEN 0 AND 1000))
            THEN RAISE EXCEPTION 'Web verified accounting unavailable.'; END IF;
        END IF;
    END LOOP;
END;
$web_validate$;
"""
