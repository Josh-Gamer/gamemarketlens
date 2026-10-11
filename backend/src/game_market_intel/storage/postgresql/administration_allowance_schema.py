"""Atomic, day-scoped allowance changes over guarded administration authority.

These functions never activate public policy, rewrite usage/fees, or create work.
The append-only change receipt is also the audit; its owner notification commits
in the same transaction. A new request must match the complete locked snapshot.
"""

TABLES = (
    "administration_allowances",
    "administration_allowance_changes",
    "administration_allowance_notifications",
)

DDL = """
CREATE TABLE gmi.administration_allowances (
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    day date NOT NULL CHECK(isfinite(day)),
    policy_version text NOT NULL REFERENCES gmi.daily_product_policies(version),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    limits jsonb NOT NULL CHECK(jsonb_typeof(limits)='object'
        AND octet_length(limits::text)<=1024),
    PRIMARY KEY(owner_user_id,day,policy_version)
);
CREATE TABLE gmi.administration_allowance_changes (
    request_id uuid PRIMARY KEY
        CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    request jsonb NOT NULL CHECK(jsonb_typeof(request)='object'
        AND octet_length(request::text)<=2048),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'
        AND octet_length(receipt::text)<=4096),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at))
);
CREATE INDEX administration_allowance_changes_owner
    ON gmi.administration_allowance_changes(owner_user_id,occurred_at,request_id);
CREATE TABLE gmi.administration_allowance_notifications (
    notification_id uuid PRIMARY KEY
        REFERENCES gmi.administration_allowance_changes(request_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    acknowledged_at timestamptz CHECK(isfinite(acknowledged_at)
        AND acknowledged_at>=created_at)
);
"""

LOCK = """
CREATE FUNCTION gmi.administration_allowance_lock(p_actor uuid,p_target uuid,
    p_capability text) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $allowance$
BEGIN
    IF p_target IS NULL OR p_target='00000000-0000-0000-0000-000000000000'::uuid
       OR p_actor IS NULL OR gmi.password_policy_lock() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501'; END IF;
    -- Freeze policy before sorted owners. Opposing administrator/target pairs
    -- cannot acquire owners in opposite orders. Never acquire an execution or
    -- fee lock after these owners.
    PERFORM singleton FROM gmi.daily_product_control WHERE singleton=1 FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Allowance policy unavailable.'; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,p_target)
        ORDER BY user_id FOR UPDATE;
    PERFORM gmi.administration_guard(p_actor,p_capability);
    PERFORM user_id FROM gmi.users WHERE user_id=p_target
        AND status='active' AND deleted_at IS NULL;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Administration target unavailable.' USING ERRCODE='42501';
    END IF;
    RETURN true;
END $allowance$;
"""

STATE = """
CREATE FUNCTION gmi.administration_allowance_state(p_target uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $allowance$
DECLARE stamp timestamptz; today date; policy jsonb; usage_value jsonb;
    item gmi.administration_allowances%ROWTYPE; values_json jsonb; state jsonb;
BEGIN
    -- Internal only: caller holds policy and target-owner locks.
    stamp:=clock_timestamp(); today:=(stamp AT TIME ZONE 'UTC')::date;
    SELECT p.limits INTO policy FROM gmi.daily_product_control c
        JOIN gmi.daily_product_policies p ON p.version=c.active_version
        WHERE c.singleton=1;
    IF policy IS NULL THEN RAISE EXCEPTION 'Allowance policy inactive.'; END IF;
    SELECT usage INTO usage_value FROM gmi.daily_product_days
        WHERE owner_user_id=p_target AND day=today;
    IF usage_value IS NULL THEN
        usage_value:=jsonb_build_object('owner_user_id',p_target,
            'window',jsonb_build_object('day',today,
                'starts_at',to_char(today,'YYYY-MM-DD')||'T00:00:00Z',
                'resets_at',to_char(today+1,'YYYY-MM-DD')||'T00:00:00Z'),
            'successful_reports',0,'reserved_reports',0,'paid_attempts',0,
            'reserved_attempts',0,'spent_units',0,'held_units',0);
    END IF;
    SELECT * INTO item FROM gmi.administration_allowances
        WHERE owner_user_id=p_target AND day=today
            AND policy_version=policy->>'version';
    values_json:=COALESCE(item.limits,policy-'version'-'timezone');
    state:=jsonb_build_object('target_user_id',p_target,'day',today,
        'policy',policy,'usage',usage_value,'current',values_json,
        'revision',COALESCE(item.revision,0),
        'exempt',gmi.designated_test_account(p_target));
    RETURN state||jsonb_build_object('observed_at',stamp,'snapshot_sha256',
        encode(sha256(convert_to(state::text,'UTF8')),'hex'));
END $allowance$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_allowance(p_actor uuid,p_target uuid,
    p_request uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $allowance$
DECLARE state jsonb;
BEGIN
    PERFORM gmi.administration_allowance_lock(p_actor,p_target,'observe');
    state:=gmi.administration_allowance_state(p_target);
    PERFORM gmi.administration_record(p_request,p_actor,'allowance_read',
        jsonb_build_object('target',p_target,
            'snapshot_sha256',state->>'snapshot_sha256'));
    RETURN state;
END $allowance$;
"""

APPLY = """
CREATE FUNCTION gmi.change_administration_allowance(p_actor uuid,p_request uuid,
    p_target uuid,p_snapshot text,p_values jsonb,p_reason text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $allowance$
DECLARE state jsonb; prior gmi.administration_allowance_changes%ROWTYPE;
    request_value jsonb; receipt_value jsonb; committed jsonb; remaining jsonb;
    key text; stamp timestamptz; today date; next_revision integer;
BEGIN
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
        OR p_snapshot IS NULL OR p_snapshot !~ '^[0-9a-f]{64}$'
        OR p_reason IS NULL OR p_reason NOT IN(
            'service_incident','support_correction','approved_supplement',
            'revoke_supplement')
        OR p_values IS NULL OR jsonb_typeof(p_values)<>'object'
        OR octet_length(p_values::text)>1024
    THEN RAISE EXCEPTION 'Allowance request invalid.'; END IF;
    IF (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(p_values) k)
        IS DISTINCT FROM ARRAY['paid_attempts','risk_units','successful_reports']
    THEN RAISE EXCEPTION 'Allowance values invalid.'; END IF;
    FOREACH key IN ARRAY ARRAY['paid_attempts','risk_units','successful_reports'] LOOP
        IF jsonb_typeof(p_values->key) IS DISTINCT FROM 'number'
            OR p_values->>key !~ '^(0|[1-9][0-9]{0,15})$'
        THEN RAISE EXCEPTION 'Allowance values invalid.'; END IF;
    END LOOP;
    IF (p_values->>'paid_attempts')::bigint>1000000
        OR (p_values->>'successful_reports')::bigint>1000000
        OR (p_values->>'risk_units')::bigint>9000000000000000
    THEN RAISE EXCEPTION 'Allowance values invalid.'; END IF;
    PERFORM gmi.administration_allowance_lock(p_actor,p_target,'adjust_allowance');
    request_value:=jsonb_build_object('target',p_target,'snapshot',p_snapshot,
        'values',p_values,'reason',p_reason);
    SELECT * INTO prior FROM gmi.administration_allowance_changes
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.actor_user_id IS DISTINCT FROM p_actor
            OR prior.owner_user_id IS DISTINCT FROM p_target
            OR prior.request IS DISTINCT FROM request_value
        THEN RAISE EXCEPTION 'Allowance request conflict.'; END IF;
        -- Historical replay must not apply the old allowance to the new day.
        RETURN prior.receipt;
    END IF;
    state:=gmi.administration_allowance_state(p_target);
    IF state->>'snapshot_sha256' IS DISTINCT FROM p_snapshot
        OR (state->>'revision')::bigint>=2147483647
        OR state->'exempt' IS DISTINCT FROM 'false'::jsonb
        OR state->'current'=p_values
    THEN RAISE EXCEPTION 'Allowance preview stale or unavailable.'; END IF;
    committed:=jsonb_build_object(
        'successful_reports',(state#>>'{usage,successful_reports}')::bigint+
            (state#>>'{usage,reserved_reports}')::bigint,
        'paid_attempts',(state#>>'{usage,paid_attempts}')::bigint+
            (state#>>'{usage,reserved_attempts}')::bigint,
        'risk_units',(state#>>'{usage,spent_units}')::bigint+
            (state#>>'{usage,held_units}')::bigint);
    remaining:='{}'::jsonb;
    FOREACH key IN ARRAY ARRAY['paid_attempts','risk_units','successful_reports'] LOOP
        IF (p_values->>key)::bigint<(committed->>key)::bigint THEN
            RAISE EXCEPTION 'Allowance cannot remove committed capacity.';
        END IF;
        remaining:=remaining||jsonb_build_object(key,
            (p_values->>key)::bigint-(committed->>key)::bigint);
    END LOOP;
    stamp:=clock_timestamp(); today:=(stamp AT TIME ZONE 'UTC')::date;
    IF state->>'day' IS DISTINCT FROM today::text THEN
        RAISE EXCEPTION 'Allowance preview expired.';
    END IF;
    next_revision:=(state->>'revision')::integer+1;
    receipt_value:=jsonb_build_object('request_id',p_request,'target_user_id',p_target,
        'day',today,'policy_version',state#>>'{policy,version}',
        'previous',state->'current','proposed',p_values,'committed',committed,
        'remaining',remaining,'expires_at',((today+1)::timestamp AT TIME ZONE 'UTC'),
        'next_revision',next_revision,'reason',p_reason);
    INSERT INTO gmi.administration_allowances
        (owner_user_id,day,policy_version,revision,limits)
        VALUES(p_target,today,state#>>'{policy,version}',next_revision,p_values)
        ON CONFLICT(owner_user_id,day,policy_version) DO UPDATE
            SET revision=EXCLUDED.revision,limits=EXCLUDED.limits;
    INSERT INTO gmi.administration_allowance_changes
        (request_id,actor_user_id,owner_user_id,request,receipt,occurred_at)
        VALUES(p_request,p_actor,p_target,request_value,receipt_value,stamp);
    INSERT INTO gmi.administration_allowance_notifications
        (notification_id,owner_user_id,created_at) VALUES(p_request,p_target,stamp);
    RETURN receipt_value;
END $allowance$;
"""

FUNCTIONS = (
    ("administration_allowance_lock(uuid,uuid,text)", LOCK, False),
    ("administration_allowance_state(uuid)", STATE, False),
    ("read_administration_allowance(uuid,uuid,uuid)", READ, True),
    ("change_administration_allowance(uuid,uuid,uuid,text,jsonb,text)", APPLY, True),
)
