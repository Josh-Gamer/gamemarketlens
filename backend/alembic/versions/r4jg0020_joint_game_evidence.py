"""Phase 6G R4 joint admission: no default grant, no quota refund or unsafe downgrade.

Revision r4jg0020; sole predecessor r4oc0019.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "r4jg0020"
down_revision: str | Sequence[str] | None = "r4oc0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "joint_identity_manifests",
    "joint_source_grants",
    "joint_runs",
    "joint_source_permits",
)
DDL = """
CREATE TABLE gmi.joint_identity_manifests (
    manifest_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    scope_sha256 text NOT NULL CHECK (scope_sha256 ~ '^[0-9a-f]{64}$'),
    scope jsonb NOT NULL CHECK (jsonb_typeof(scope)='object' AND octet_length(scope::text)<=65536),
    verified_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at>verified_at AND expires_at<=verified_at+interval '24 hours'),
    revoked boolean NOT NULL,
    UNIQUE(manifest_id,owner_user_id,scope_sha256)
);
CREATE TABLE gmi.joint_source_grants (
    grant_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    provider text NOT NULL CHECK (provider IN ('igdb','wikidata','steam','itad','opencritic')),
    account_reference text NOT NULL CHECK (char_length(account_reference) BETWEEN 1 AND 160),
    window_reference uuid NOT NULL,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at>starts_at),
    scope_sha256 text NOT NULL CHECK (scope_sha256 ~ '^[0-9a-f]{64}$'),
    permission_snapshot jsonb NOT NULL CHECK (jsonb_typeof(permission_snapshot)='object' AND octet_length(permission_snapshot::text)<=16384),
    request_limit bigint NOT NULL CHECK (request_limit BETWEEN 0 AND 100000),
    byte_limit bigint NOT NULL CHECK (byte_limit BETWEEN 0 AND 10737418240),
    requests_occupied bigint NOT NULL CHECK (requests_occupied BETWEEN 0 AND request_limit),
    bytes_occupied bigint NOT NULL CHECK (bytes_occupied BETWEEN 0 AND byte_limit),
    revoked boolean NOT NULL,
    UNIQUE(provider,account_reference,window_reference),
    UNIQUE(grant_id,owner_user_id,scope_sha256)
);
CREATE TABLE gmi.joint_runs (
    run_id uuid PRIMARY KEY REFERENCES gmi.research_cost_operations(operation_id),
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    manifest_id uuid NOT NULL,
    scope_sha256 text NOT NULL,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK (octet_length(credential_digest)=32),
    admitted_at timestamptz NOT NULL,
    deadline timestamptz NOT NULL CHECK (deadline<=admitted_at+interval '240 seconds'),
    closed boolean NOT NULL,
    FOREIGN KEY(manifest_id,owner_user_id,scope_sha256)
      REFERENCES gmi.joint_identity_manifests(manifest_id,owner_user_id,scope_sha256),
    UNIQUE(run_id,owner_user_id,scope_sha256)
);
CREATE TABLE gmi.joint_source_permits (
    permit_id uuid PRIMARY KEY,
    run_id uuid NOT NULL,
    owner_user_id uuid NOT NULL,
    scope_sha256 text NOT NULL,
    grant_id uuid NOT NULL,
    stream text NOT NULL CHECK (stream IN ('igdb','wikidata','steam_store','steam_reviews','itad','opencritic')),
    request_key text NOT NULL CHECK (request_key IN ('token','validate','games','revoke','entity','labels','store','english_positive','english_negative','schinese_positive','schinese_negative','lookup','info','prices','detail','score_desc','score_asc')),
    occupied_at timestamptz NOT NULL,
    maximum_bytes integer NOT NULL CHECK (maximum_bytes BETWEEN 1 AND 1048576),
    response_observed boolean NOT NULL,
    completed boolean NOT NULL,
    received_bytes integer CHECK (received_bytes BETWEEN 0 AND maximum_bytes),
    FOREIGN KEY(run_id,owner_user_id,scope_sha256) REFERENCES gmi.joint_runs(run_id,owner_user_id,scope_sha256),
    FOREIGN KEY(grant_id,owner_user_id,scope_sha256) REFERENCES gmi.joint_source_grants(grant_id,owner_user_id,scope_sha256),
    UNIQUE(run_id,stream,request_key)
);
"""  # noqa: E501 - preserve the accepted SQL/catalog text.

COMMAND = """
CREATE FUNCTION gmi.joint_source_command(
    p_owner uuid,p_run uuid,p_action text,p_manifest uuid,p_scope text,
    p_grant uuid,p_permit uuid,p_stream text,p_key text,p_bytes integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $joint_command$
DECLARE
    run gmi.joint_runs%ROWTYPE;
    manifest gmi.joint_identity_manifests%ROWTYPE;
    grant_row gmi.joint_source_grants%ROWTYPE;
    provider_name text;
    source_cap integer;
    byte_cap integer;
    current_time_utc timestamptz;
BEGIN
    IF p_owner IS NULL OR p_run IS NULL OR p_scope IS NULL
       OR p_owner IS DISTINCT FROM
          NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL
       OR p_action NOT IN (
            'admit','source','renew','model','publish','permit',
            'observe','finish','close')
    THEN RAISE EXCEPTION 'Joint admission unavailable.'; END IF;
    SELECT * INTO run FROM gmi.joint_runs WHERE run_id=p_run FOR UPDATE;
    IF FOUND AND (run.owner_user_id IS DISTINCT FROM p_owner
       OR run.manifest_id IS DISTINCT FROM p_manifest
       OR run.scope_sha256 IS DISTINCT FROM p_scope
       OR run.session_id IS DISTINCT FROM
          NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR run.credential_digest IS DISTINCT FROM decode(
          NULLIF(current_setting('app.password_credential_digest',true),''),'hex'))
    THEN RAISE EXCEPTION 'Joint admission unavailable.'; END IF;
    -- Settlement checks the original operation proof without extending activity.
    IF p_action='close' THEN
        UPDATE gmi.joint_runs SET closed=true
            WHERE run_id=p_run AND owner_user_id=p_owner;
        RETURN jsonb_build_object('outcome','closed'); END IF;
    IF p_action IN ('observe','finish') THEN
        IF run.run_id IS NULL THEN
            RAISE EXCEPTION 'Joint observation unavailable.'; END IF;
        UPDATE gmi.joint_source_permits SET completed=true,
            response_observed=(p_action='observe'),received_bytes=p_bytes
        WHERE permit_id=p_permit AND run_id=p_run AND owner_user_id=p_owner
          AND NOT completed;
        IF NOT FOUND THEN RAISE EXCEPTION 'Joint observation unavailable.'; END IF;
        RETURN jsonb_build_object('outcome','observed'); END IF;
    IF p_action='permit' AND p_stream='igdb' AND p_key='revoke' THEN
        SELECT * INTO grant_row FROM gmi.joint_source_grants
            WHERE grant_id=p_grant FOR UPDATE;
        IF NOT FOUND OR run.run_id IS NULL OR run.closed
           OR grant_row.owner_user_id IS DISTINCT FROM p_owner
           OR grant_row.scope_sha256 IS DISTINCT FROM p_scope
           OR grant_row.provider<>'igdb' OR p_bytes IS DISTINCT FROM 1024
           OR clock_timestamp()>=run.admitted_at+interval '124 seconds'
           OR grant_row.requests_occupied>=grant_row.request_limit
           OR grant_row.bytes_occupied+1024>grant_row.byte_limit
           OR NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits
                WHERE run_id=p_run AND grant_id=p_grant AND stream='igdb'
                AND request_key='token' AND response_observed)
        THEN RAISE EXCEPTION 'Joint cleanup unavailable.'; END IF;
        INSERT INTO gmi.joint_source_permits VALUES(
            p_permit,p_run,p_owner,p_scope,p_grant,'igdb','revoke',
            clock_timestamp(),1024,false,false,NULL);
        UPDATE gmi.joint_source_grants SET requests_occupied=requests_occupied+1,
            bytes_occupied=bytes_occupied+1024 WHERE grant_id=p_grant;
        RETURN jsonb_build_object('outcome','permitted','remaining_requests',
            grant_row.request_limit-grant_row.requests_occupied-1); END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
        RETURN jsonb_build_object('outcome','authentication_required');
    END IF;
    IF p_action='admit' THEN
        IF run.run_id IS NOT NULL THEN RAISE EXCEPTION 'Joint run already admitted.'; END IF;
        SELECT * INTO manifest FROM gmi.joint_identity_manifests
            WHERE manifest_id=p_manifest AND owner_user_id=p_owner FOR SHARE;
        current_time_utc:=clock_timestamp();
        IF NOT FOUND OR manifest.revoked OR manifest.scope_sha256<>p_scope
           OR manifest.verified_at>current_time_utc
           OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
              <current_time_utc+interval '240 seconds'
           OR NOT EXISTS (SELECT 1 FROM gmi.research_cost_operations WHERE
               operation_id=p_run AND owner_user_id=p_owner AND NOT closed)
        THEN RAISE EXCEPTION 'Joint admission unavailable.'; END IF;
        INSERT INTO gmi.joint_runs VALUES(p_run,p_owner,p_manifest,p_scope,
            NULLIF(current_setting('app.password_session_id',true),'')::uuid,
            decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
            current_time_utc,current_time_utc+interval '240 seconds',false);
        RETURN jsonb_build_object('outcome','admitted','scope',manifest.scope,
            'verified_at',manifest.verified_at,'expires_at',manifest.expires_at);
    END IF;
    IF run.run_id IS NULL OR (run.closed AND p_action<>'publish') THEN
        RAISE EXCEPTION 'Joint admission unavailable.'; END IF;
    SELECT * INTO manifest FROM gmi.joint_identity_manifests
        WHERE manifest_id=run.manifest_id FOR SHARE;
    current_time_utc:=clock_timestamp();
    IF NOT FOUND OR manifest.revoked OR manifest.verified_at>current_time_utc
       OR current_time_utc>=run.deadline THEN
        RAISE EXCEPTION 'Joint identity unavailable.'; END IF;
    IF p_action='renew' THEN
        IF EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b
            WHERE NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                WHERE p.run_id=p_run AND p.stream=b->>'stream'
                AND p.completed AND p.response_observed
                AND (p.request_key=CASE p.stream
                    WHEN 'igdb' THEN 'games' WHEN 'wikidata' THEN 'entity'
                    WHEN 'steam_store' THEN 'store' WHEN 'itad' THEN 'info'
                    WHEN 'opencritic' THEN 'detail' ELSE NULL END
                    OR p.stream='steam_reviews')))
        THEN RAISE EXCEPTION 'Joint renewal evidence unavailable.'; END IF;
        UPDATE gmi.joint_identity_manifests SET verified_at=current_time_utc,
            expires_at=current_time_utc+interval '24 hours'
            WHERE manifest_id=run.manifest_id AND NOT revoked;
        IF NOT FOUND THEN RAISE EXCEPTION 'Joint renewal unavailable.'; END IF;
        RETURN jsonb_build_object('outcome','renewed'); END IF;
    IF p_action IN ('model','publish') THEN
        PERFORM g.grant_id FROM gmi.joint_source_grants g
            WHERE EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                WHERE p.run_id=p_run AND p.grant_id=g.grant_id)
            ORDER BY g.grant_id FOR SHARE;
        current_time_utc:=clock_timestamp();
        IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
            RETURN jsonb_build_object('outcome','authentication_required'); END IF;
        IF current_time_utc>=run.deadline
           OR manifest.expires_at<=current_time_utc
           OR EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                JOIN gmi.joint_source_grants g ON g.grant_id=p.grant_id
                WHERE p.run_id=p_run AND
                    (NOT p.completed OR g.revoked OR g.ends_at<=current_time_utc))
           OR EXISTS (SELECT 1 FROM jsonb_array_elements(
                    manifest.scope->'use_versions') u
                WHERE (u->>'retention_until')::timestamptz<=current_time_utc
                    AND EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                        WHERE p.run_id=p_run AND p.stream=u->>'stream'))
        THEN RAISE EXCEPTION 'Joint use permission unavailable.'; END IF;
        RETURN jsonb_build_object('outcome',
            CASE p_action WHEN 'model' THEN 'model_ready'
                ELSE 'publication_ready' END); END IF;
    provider_name:=CASE WHEN p_stream IN ('steam_store','steam_reviews')
        THEN 'steam' ELSE p_stream END;
    SELECT * INTO grant_row FROM gmi.joint_source_grants WHERE grant_id=p_grant FOR UPDATE;
    current_time_utc:=clock_timestamp();
    IF NOT FOUND OR grant_row.owner_user_id<>p_owner OR grant_row.scope_sha256<>p_scope
       OR grant_row.provider<>provider_name OR grant_row.revoked
       OR current_time_utc<grant_row.starts_at OR current_time_utc>=grant_row.ends_at
       OR current_time_utc>=run.deadline
       OR current_time_utc>=run.admitted_at+interval '120 seconds'
    THEN RAISE EXCEPTION 'Joint permit unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
        RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    SELECT * INTO manifest FROM gmi.joint_identity_manifests WHERE manifest_id=run.manifest_id FOR SHARE;
    IF manifest.revoked OR NOT (manifest.scope->'requested_streams' ? p_stream)
       OR NOT EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b WHERE b->>'stream'=p_stream)
       OR NOT EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'use_versions') u
            WHERE u->>'stream'=p_stream AND (u->>'storage')::boolean
            AND (u->>'display')::boolean AND (u->>'export')::boolean
            AND (u->>'retention_until')::timestamptz>current_time_utc
            AND grant_row.permission_snapshot->'use_versions'->>p_stream=u->>'version')
       OR grant_row.permission_snapshot->>'incremental_spend_ceiling'
            IS DISTINCT FROM '0'
       OR grant_row.permission_snapshot->>'overage_exposure'
            IS DISTINCT FROM 'false'
       OR grant_row.permission_snapshot->>'entitlement'
            NOT IN ('public_no_account','free_allowance','prepaid_allowance')
       OR grant_row.permission_snapshot->>'entitlement' IS NULL
    THEN RAISE EXCEPTION 'Joint use permission unavailable.'; END IF;
    source_cap:=CASE p_stream WHEN 'igdb' THEN 4 WHEN 'wikidata' THEN 2
        WHEN 'steam_store' THEN 1 WHEN 'steam_reviews' THEN 4
        WHEN 'opencritic' THEN 3 WHEN 'itad' THEN 3 ELSE NULL END;
    IF source_cap IS NULL THEN
        RAISE EXCEPTION 'Joint source unavailable.'; END IF;
    IF EXISTS (SELECT 1 FROM gmi.joint_source_permits
        WHERE grant_id=p_grant AND NOT completed) THEN
        RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;
    IF p_action='source' THEN
        IF grant_row.requests_occupied>=grant_row.request_limit
           OR grant_row.bytes_occupied>=grant_row.byte_limit THEN
            RETURN jsonb_build_object('outcome','quota_exhausted'); END IF;
        RETURN jsonb_build_object('outcome','source_ready'); END IF;
    byte_cap:=CASE
        WHEN p_stream='igdb' AND p_key IN ('token','validate') THEN 8192
        WHEN p_stream='igdb' AND p_key='revoke' THEN 1024
        WHEN p_stream='igdb' AND p_key='games' THEN 262144
        WHEN p_stream='wikidata' AND p_key='entity' THEN 524288
        WHEN p_stream='wikidata' AND p_key='labels' THEN 262144
        WHEN p_stream='steam_store' AND p_key='store' THEN 1048576
        WHEN p_stream='steam_reviews' AND p_key IN ('english_positive','english_negative','schinese_positive','schinese_negative') THEN 524288
        WHEN p_stream='itad' AND p_key='lookup' THEN 65536
        WHEN p_stream='itad' AND p_key='info' THEN 262144
        WHEN p_stream='itad' AND p_key='prices' THEN 131072
        WHEN p_stream='opencritic' AND p_key IN ('detail','score_desc','score_asc') THEN 262144
        ELSE NULL END;
    IF byte_cap IS NULL OR p_bytes IS DISTINCT FROM byte_cap
       OR grant_row.requests_occupied>=grant_row.request_limit
       OR grant_row.bytes_occupied+p_bytes>grant_row.byte_limit
       OR (SELECT count(*) FROM gmi.joint_source_permits WHERE run_id=p_run AND stream=p_stream)>=source_cap
    THEN RETURN jsonb_build_object('outcome','quota_exhausted'); END IF;
    INSERT INTO gmi.joint_source_permits VALUES(p_permit,p_run,p_owner,p_scope,p_grant,
        p_stream,p_key,current_time_utc,p_bytes,false,false,NULL);
    UPDATE gmi.joint_source_grants SET requests_occupied=requests_occupied+1,
        bytes_occupied=bytes_occupied+p_bytes WHERE grant_id=p_grant;
    RETURN jsonb_build_object('outcome','permitted','remaining_requests',
        grant_row.request_limit-grant_row.requests_occupied-1);
END;
$joint_command$;
"""  # noqa: E501 - preserve the fingerprinted function body.
SIGNATURE = (
    "gmi.joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
)

REGISTRY = """
CREATE FUNCTION gmi.configure_joint_sources(p_document jsonb)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $joint_configure$
DECLARE
    m jsonb;
    g jsonb;
    permission jsonb;
    owner_id uuid;
    scope_hash text;
BEGIN
    IF jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>131072
       OR jsonb_typeof(p_document->'grants') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_document->'grants')>5 THEN
        RAISE EXCEPTION 'Joint configuration unavailable.'; END IF;
    owner_id:=(p_document->>'owner_user_id')::uuid;
    scope_hash:=p_document->>'scope_sha256';
    m:=p_document->'manifest';
    IF jsonb_typeof(m) IS DISTINCT FROM 'object'
       OR m->>'revoked' IS DISTINCT FROM 'false'
       OR (m->>'verified_at')::timestamptz>clock_timestamp()
       OR (m->>'expires_at')::timestamptz<=clock_timestamp() THEN
        RAISE EXCEPTION 'Joint manifest unavailable.'; END IF;
    -- An overlapping account/window cannot mint another budget under a new UUID.
    LOCK TABLE gmi.joint_source_grants IN SHARE ROW EXCLUSIVE MODE;
    INSERT INTO gmi.joint_identity_manifests VALUES(
        (m->>'manifest_id')::uuid,owner_id,scope_hash,m->'scope',
        (m->>'verified_at')::timestamptz,(m->>'expires_at')::timestamptz,false);
    FOR g IN SELECT value FROM jsonb_array_elements(p_document->'grants') LOOP
        permission:=g->'permission_snapshot';
        IF (g->>'owner_user_id')::uuid IS DISTINCT FROM owner_id
           OR g->>'scope_sha256' IS DISTINCT FROM scope_hash
           OR permission->>'incremental_spend_ceiling' IS DISTINCT FROM '0'
           OR permission->>'overage_exposure' IS DISTINCT FROM 'false'
           OR permission->>'entitlement' IS NULL
           OR permission->>'entitlement'
              NOT IN ('public_no_account','free_allowance','prepaid_allowance')
           OR NULLIF(permission->>'approval_reference','') IS NULL
           OR NULLIF(permission->>'plan','') IS NULL
           OR jsonb_typeof(permission->'use_versions') IS DISTINCT FROM 'object'
           OR permission->'use_versions'='{}'::jsonb
           OR EXISTS (SELECT 1 FROM jsonb_each_text(permission->'use_versions') u
                WHERE NOT EXISTS (
                    SELECT 1 FROM jsonb_array_elements(m->'scope'->'use_versions') v
                    WHERE v->>'stream'=u.key AND v->>'version'=u.value))
           OR EXISTS (SELECT 1 FROM gmi.joint_source_grants prior
                WHERE prior.provider=g->>'provider'
                AND prior.account_reference=g->>'account_reference'
                AND prior.starts_at<(g->>'ends_at')::timestamptz
                AND prior.ends_at>(g->>'starts_at')::timestamptz)
        THEN RAISE EXCEPTION 'Joint grant unavailable.'; END IF;
        IF g->>'provider' IN ('steam','wikidata') AND (
            permission->>'entitlement' IS DISTINCT FROM 'public_no_account'
            OR permission->>'plan' IS DISTINCT FROM 'not_applicable'
            OR g->>'account_reference' IS DISTINCT FROM 'not_applicable')
        THEN RAISE EXCEPTION 'Joint public grant unavailable.'; END IF;
        INSERT INTO gmi.joint_source_grants VALUES(
            (g->>'grant_id')::uuid,owner_id,g->>'provider',g->>'account_reference',
            (g->>'window_reference')::uuid,(g->>'starts_at')::timestamptz,
            (g->>'ends_at')::timestamptz,scope_hash,permission,
            (g->>'request_limit')::bigint,(g->>'byte_limit')::bigint,0,0,false);
    END LOOP;
    RETURN jsonb_build_object('outcome','configured');
END;
$joint_configure$;

CREATE FUNCTION gmi.read_joint_sources(p_owner uuid,p_manifest uuid,p_scope text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $joint_read$
DECLARE
    m gmi.joint_identity_manifests%ROWTYPE;
    grants jsonb;
BEGIN
    IF p_owner IS NULL OR p_scope IS NULL OR p_owner IS DISTINCT FROM
       NULLIF(current_setting('app.current_user_id',true),'')::uuid THEN
        RAISE EXCEPTION 'Joint registry unavailable.'; END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
        RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    SELECT * INTO m FROM gmi.joint_identity_manifests
        WHERE manifest_id=p_manifest AND owner_user_id=p_owner
        AND scope_sha256=p_scope AND NOT revoked;
    IF NOT FOUND THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    SELECT COALESCE(jsonb_object_agg(provider,grant_id),'{}'::jsonb) INTO grants
        FROM gmi.joint_source_grants WHERE owner_user_id=p_owner
        AND scope_sha256=p_scope AND NOT revoked
        AND starts_at<=clock_timestamp() AND ends_at>clock_timestamp();
    RETURN jsonb_build_object('outcome','available','registry',jsonb_build_object(
        'manifest',jsonb_build_object('manifest_id',m.manifest_id,'scope',m.scope,
            'verified_at',m.verified_at,'expires_at',m.expires_at,'revoked',m.revoked),
        'grants',grants));
END;
$joint_read$;

CREATE FUNCTION gmi.revoke_joint_sources(p_owner uuid,p_manifest uuid,p_grant uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $joint_revoke$
BEGIN
    IF p_owner IS NULL OR (p_manifest IS NULL)=(p_grant IS NULL) THEN
        RAISE EXCEPTION 'Joint revocation unavailable.'; END IF;
    IF p_manifest IS NOT NULL THEN
        UPDATE gmi.joint_identity_manifests SET revoked=true
            WHERE manifest_id=p_manifest AND owner_user_id=p_owner;
    ELSE
        UPDATE gmi.joint_source_grants SET revoked=true
            WHERE grant_id=p_grant AND owner_user_id=p_owner;
    END IF;
    IF NOT FOUND THEN RAISE EXCEPTION 'Joint revocation unavailable.'; END IF;
    RETURN jsonb_build_object('outcome','revoked');
END;
$joint_revoke$;
"""


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""DO $guard$ BEGIN
        IF (SELECT version_num FROM public.gmi_alembic_version)<>'r4oc0019'
        THEN RAISE EXCEPTION 'Joint predecessor mismatch.'; END IF;
        END $guard$""")
    op.execute(DDL)
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(
            f"GRANT SELECT,INSERT,UPDATE ON gmi.{table} TO gmi_auth_function_owner"
        )
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(COMMAND)
    op.execute(REGISTRY)
    for signature, role in (
        (SIGNATURE, "gmi_authenticated_runtime"),
        ("gmi.read_joint_sources(uuid,uuid,text)", "gmi_authenticated_runtime"),
        ("gmi.configure_joint_sources(jsonb)", "gmi_operator_runtime"),
        ("gmi.revoke_joint_sources(uuid,uuid,uuid)", "gmi_operator_runtime"),
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {role}")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""
        DO $joint_reports$
        DECLARE
            previous_operation text;
            previous_public text;
        BEGIN
            LOCK TABLE gmi.automatic_reports IN ACCESS EXCLUSIVE MODE;
            SELECT substring(pg_get_constraintdef(oid) FROM 7)
                INTO STRICT previous_operation FROM pg_constraint
                WHERE conrelid='gmi.automatic_reports'::regclass
                  AND conname='ck_automatic_reports_operation_family'
                  AND contype='c' AND convalidated;
            SELECT substring(pg_get_constraintdef(oid) FROM 7)
                INTO STRICT previous_public FROM pg_constraint
                WHERE conrelid='gmi.automatic_reports'::regclass
                  AND conname='ck_automatic_reports_public_contract'
                  AND contype='c' AND convalidated;
            ALTER TABLE gmi.automatic_reports
                DROP CONSTRAINT ck_automatic_reports_operation_family;
            ALTER TABLE gmi.automatic_reports
                DROP CONSTRAINT ck_automatic_reports_public_contract;
            EXECUTE format('ALTER TABLE gmi.automatic_reports ADD CONSTRAINT
                ck_automatic_reports_operation_family CHECK ((%s) OR (
                operation = %L AND report_family = %L))',previous_operation,
                'research_report_joint_game_evidence_run','joint_game_evidence');
            EXECUTE format('ALTER TABLE gmi.automatic_reports ADD CONSTRAINT
                ck_automatic_reports_public_contract CHECK ((
                operation <> %L AND (%s)) OR (
                operation = %L AND report_family = %L AND public_schema_version = %L
                AND report_contract_version = %L AND outer_schema_version = %L
                AND outer_schema_version IS NOT NULL
                AND metadata_version = 2 AND lineage_version = 2))',
                'research_report_joint_game_evidence_run', previous_public,
                'research_report_joint_game_evidence_run',
                'joint_game_evidence','automatic_joint_game_report_v1',
                'joint_game_report_v1','selected_joint_game_evidence_v1');
        END;
        $joint_reports$;
    """)


def downgrade() -> None:
    # Closed forward repair is the supported boundary. Source occupations and
    # security/audit state are never erased by a schema rollback.
    raise RuntimeError(
        "Joint admission requires closed forward repair; downgrade is not lossless."
    )
