"""Inactive independent supplier allowance primitives; no runtime grants.

The eventual commercial binding owner must validate current product/session/
identity/source/lease authority before using these internal helpers. A quota
reservation alone grants none of those rights. No installer imports this module.
"""

# Fixed reviewed SQL literals; caller-owned short transactions, never provider I/O.
# ruff: noqa: E501

TABLES = (
    "gamalytic_allowance_policies",
    "gamalytic_allowance_control",
    "gamalytic_allowance_requests",
)
CONFIGURE_SIGNATURE = "configure_gamalytic_allowance(integer,bytea)"
RESERVE_SIGNATURE = "reserve_gamalytic_allowance(uuid,uuid,uuid,text,text)"
COMMAND_SIGNATURE = "gamalytic_allowance_command(uuid,uuid,text,integer,text)"
FUNCTION_SIGNATURES = (
    CONFIGURE_SIGNATURE,
    RESERVE_SIGNATURE,
    COMMAND_SIGNATURE,
)

DDL = """
CREATE TABLE gmi.gamalytic_allowance_policies (
    revision integer PRIMARY KEY CHECK(revision>0),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 4096),
    sha256 text UNIQUE NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    policy jsonb NOT NULL CHECK(policy=convert_from(content,'UTF8')::jsonb),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    CHECK((policy->>'revision')::integer IS NOT DISTINCT FROM revision)
);
CREATE TABLE gmi.gamalytic_allowance_control (
    singleton smallint PRIMARY KEY CHECK(singleton=1),
    revision integer REFERENCES gmi.gamalytic_allowance_policies(revision)
);
INSERT INTO gmi.gamalytic_allowance_control(singleton) VALUES(1);
CREATE TABLE gmi.gamalytic_allowance_requests (
    operation_id uuid PRIMARY KEY CHECK(operation_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid NOT NULL CHECK(owner_user_id<>'00000000-0000-0000-0000-000000000000'),
    attempt_id uuid NOT NULL CHECK(attempt_id<>'00000000-0000-0000-0000-000000000000'),
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    allowance_sha256 text NOT NULL REFERENCES gmi.gamalytic_allowance_policies(sha256),
    state text NOT NULL CHECK(state IN('reserved','dispatched','finished','released','denied')),
    revision integer NOT NULL CHECK(revision=CASE state
        WHEN 'reserved' THEN 1 WHEN 'denied' THEN 1 WHEN 'dispatched' THEN 2
        WHEN 'released' THEN 2 WHEN 'finished' THEN 3 END),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL CHECK(isfinite(updated_at) AND updated_at>=created_at),
    dispatched_at timestamptz CHECK(isfinite(dispatched_at) AND dispatched_at>=created_at AND dispatched_at<=updated_at),
    closed_at timestamptz CHECK(isfinite(closed_at) AND closed_at=updated_at),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    CHECK((state IN('dispatched','finished'))=(dispatched_at IS NOT NULL)),
    CHECK((state IN('finished','released','denied'))=(closed_at IS NOT NULL)),
    CHECK(state NOT IN('reserved','denied') OR updated_at=created_at),
    CHECK(state<>'dispatched' OR updated_at=dispatched_at)
);
CREATE INDEX gamalytic_allowance_usage ON gmi.gamalytic_allowance_requests(state,closed_at);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_gamalytic_allowance(p_expected integer,p_content bytea)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_config$
DECLARE current_revision integer; value jsonb; keys text[]; next_revision integer; digest text;
BEGIN
    IF p_expected IS NULL OR p_expected<0 OR p_expected=2147483647
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 4096
    THEN RAISE EXCEPTION 'Gamalytic allowance configuration unavailable.'; END IF;
    value:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR p_content IS DISTINCT FROM gmi.news_binding_canonical(value,0)
    THEN RAISE EXCEPTION 'Gamalytic allowance canonical configuration differs.'; END IF;
    SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(value) key;
    IF keys IS DISTINCT FROM ARRAY['authorization_reference','enabled','request_limit','revision','version','window_seconds']
       OR value->>'version' IS DISTINCT FROM 'gamalytic-allowance-v1'
       OR jsonb_typeof(value->'enabled') IS DISTINCT FROM 'boolean'
       OR jsonb_typeof(value->'revision') IS DISTINCT FROM 'number'
       OR jsonb_typeof(value->'request_limit') IS DISTINCT FROM 'number'
       OR value->'window_seconds' IS DISTINCT FROM '86400'::jsonb
       OR jsonb_typeof(value->'authorization_reference') IS DISTINCT FROM 'string'
       OR char_length(value->>'authorization_reference') NOT BETWEEN 1 AND 160
       OR (value->>'request_limit')::integer NOT BETWEEN 1 AND 2500
       OR (value->>'revision')::integer<>p_expected+1
    THEN RAISE EXCEPTION 'Gamalytic allowance configuration differs.'; END IF;
    SELECT COALESCE(revision,0) INTO current_revision FROM gmi.gamalytic_allowance_control
        WHERE singleton=1 FOR UPDATE;
    IF current_revision IS NULL OR current_revision<>p_expected
    THEN RAISE EXCEPTION 'Gamalytic allowance revision changed.'; END IF;
    next_revision:=p_expected+1;
    digest:=encode(sha256(p_content),'hex');
    INSERT INTO gmi.gamalytic_allowance_policies(revision,content,sha256,policy,created_at)
        VALUES(next_revision,p_content,digest,value,clock_timestamp());
    UPDATE gmi.gamalytic_allowance_control SET revision=next_revision WHERE singleton=1;
    -- No old call or allowance row is deleted, released or rebased by a revision.
    RETURN digest;
END;
$gamalytic_config$;
"""

RESERVE = """
CREATE FUNCTION gmi.reserve_gamalytic_allowance(
    p_owner uuid,p_attempt uuid,p_operation uuid,p_binding text,p_allowance text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_reserve$
DECLARE active_revision integer; config gmi.gamalytic_allowance_policies%ROWTYPE;
    item gmi.gamalytic_allowance_requests%ROWTYPE; stamp timestamptz;
    occupied integer; ceiling integer; admitted boolean;
BEGIN
    -- A lock without a row update cannot refresh a repeatable-read snapshot.
    IF current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
    THEN RAISE EXCEPTION 'Gamalytic allowance requires READ COMMITTED.'; END IF;
    IF p_owner IS NULL OR p_attempt IS NULL OR p_operation IS NULL
       OR p_owner='00000000-0000-0000-0000-000000000000'::uuid
       OR p_attempt='00000000-0000-0000-0000-000000000000'::uuid
       OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
       OR p_binding IS NULL OR p_binding !~ '^[0-9a-f]{64}$'
       OR p_allowance IS NULL OR p_allowance !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Gamalytic allowance owner unavailable.'; END IF;
    -- Provider-local serialization only. All mutations use control then call order.
    SELECT revision INTO active_revision FROM gmi.gamalytic_allowance_control
        WHERE singleton=1 FOR UPDATE;
    SELECT * INTO config FROM gmi.gamalytic_allowance_policies WHERE revision=active_revision;
    SELECT * INTO item FROM gmi.gamalytic_allowance_requests
        WHERE operation_id=p_operation FOR UPDATE;
    IF item.operation_id IS NOT NULL THEN
        IF item.owner_user_id IS DISTINCT FROM p_owner OR item.attempt_id IS DISTINCT FROM p_attempt
           OR item.binding_sha256 IS DISTINCT FROM p_binding OR item.allowance_sha256 IS DISTINCT FROM p_allowance
        THEN RAISE EXCEPTION 'Gamalytic allowance replay differs.'; END IF;
        -- Read-only replay does not reset a denial, consume another unit or renew time.
        RETURN to_jsonb(item);
    END IF;
    IF config.revision IS NULL OR config.sha256 IS DISTINCT FROM p_allowance
       OR config.policy->'enabled' IS DISTINCT FROM 'true'::jsonb
    THEN RAISE EXCEPTION 'Gamalytic allowance is closed or changed.'; END IF;
    stamp:=clock_timestamp();
    ceiling:=(config.policy->>'request_limit')::integer;
    SELECT count(*) INTO occupied FROM (
        SELECT 1 FROM gmi.gamalytic_allowance_requests
        WHERE state IN('reserved','dispatched')
           OR (state='finished' AND closed_at>stamp-interval '24 hours')
        LIMIT ceiling
    ) counted;
    admitted:=occupied<ceiling;
    INSERT INTO gmi.gamalytic_allowance_requests(operation_id,owner_user_id,attempt_id,
        binding_sha256,allowance_sha256,state,revision,created_at,updated_at,closed_at)
        VALUES(p_operation,p_owner,p_attempt,p_binding,p_allowance,
            CASE WHEN admitted THEN 'reserved' ELSE 'denied' END,1,stamp,stamp,
            CASE WHEN admitted THEN NULL ELSE stamp END)
        RETURNING * INTO item;
    RETURN to_jsonb(item);
END;
$gamalytic_reserve$;
"""

COMMAND = """
CREATE FUNCTION gmi.gamalytic_allowance_command(
    p_owner uuid,p_operation uuid,p_binding text,p_revision integer,p_action text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_command$
DECLARE active_revision integer; config gmi.gamalytic_allowance_policies%ROWTYPE;
    item gmi.gamalytic_allowance_requests%ROWTYPE; stamp timestamptz; next_state text;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL OR p_revision IS NULL
       OR p_action IS NULL OR p_action NOT IN('dispatch','finish','release')
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Gamalytic allowance command unavailable.'; END IF;
    SELECT revision INTO active_revision FROM gmi.gamalytic_allowance_control
        WHERE singleton=1 FOR UPDATE;
    SELECT * INTO config FROM gmi.gamalytic_allowance_policies WHERE revision=active_revision;
    SELECT * INTO item FROM gmi.gamalytic_allowance_requests
        WHERE operation_id=p_operation AND owner_user_id=p_owner FOR UPDATE;
    IF item.operation_id IS NULL OR item.binding_sha256 IS DISTINCT FROM p_binding
       OR item.revision<>p_revision
       OR (p_action IN('dispatch','release') AND item.state<>'reserved')
       OR (p_action='finish' AND item.state<>'dispatched')
    THEN RAISE EXCEPTION 'Gamalytic allowance transition differs.'; END IF;
    IF p_action='dispatch' AND (
        config.sha256 IS DISTINCT FROM item.allowance_sha256
        OR config.policy->'enabled' IS DISTINCT FROM 'true'::jsonb)
    THEN RAISE EXCEPTION 'Gamalytic allowance dispatch is closed or changed.'; END IF;
    stamp:=clock_timestamp();
    IF stamp<item.updated_at THEN RAISE EXCEPTION 'Gamalytic allowance clock moved backwards.'; END IF;
    next_state:=CASE p_action WHEN 'dispatch' THEN 'dispatched'
        WHEN 'finish' THEN 'finished' ELSE 'released' END;
    UPDATE gmi.gamalytic_allowance_requests SET state=next_state,revision=revision+1,
        updated_at=stamp,
        dispatched_at=CASE WHEN p_action='dispatch' THEN stamp ELSE dispatched_at END,
        closed_at=CASE WHEN p_action IN('finish','release') THEN stamp ELSE NULL END
        WHERE operation_id=p_operation
        RETURNING * INTO item;
    RETURN to_jsonb(item);
END;
$gamalytic_command$;
"""


def security_statements() -> tuple[str, ...]:
    """Internal function owner only; no operator or application API is enabled."""
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY gamalytic_internal ON gmi.{name} TO gmi_auth_function_owner "
                "USING(true) WITH CHECK(true)",
            )
        )
    statements.extend(
        (
            "GRANT INSERT ON gmi.gamalytic_allowance_policies,gmi.gamalytic_allowance_requests TO gmi_auth_function_owner",
            "GRANT UPDATE(revision) ON gmi.gamalytic_allowance_control TO gmi_auth_function_owner",
            "GRANT UPDATE(state,revision,updated_at,dispatched_at,closed_at) ON gmi.gamalytic_allowance_requests TO gmi_auth_function_owner",
        )
    )
    statements.extend(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
    return tuple(statements)
