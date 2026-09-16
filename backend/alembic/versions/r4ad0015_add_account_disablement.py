"""Phase 6G — R4: single-account disablement, retaining all business data.

Revision ID: r4ad0015; sole predecessor: g18m0014.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "r4ad0015"
down_revision: str | Sequence[str] | None = "g18m0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DISABLE_SIGNATURE = "gmi.disable_account(uuid,uuid,text,text,timestamptz,timestamptz)"
INSPECT_SIGNATURE = "gmi.inspect_account_disablement(uuid,uuid,text,text)"

# The database principal, not a claimed operator name or target UUID, authenticates
# this action. No runtime SET ROLE, membership inheritance chain or migration login.
PRINCIPAL_GUARD = """
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles r
        WHERE r.rolname=session_user AND r.rolcanlogin AND NOT
        (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication
         OR r.rolbypassrls))
       OR (SELECT count(*) FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           WHERE r.rolname IN (session_user,'gmi_operator_runtime')) <> 1
       OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           JOIN pg_catalog.pg_roles c ON c.oid=m.roleid
           WHERE r.rolname=session_user AND c.rolname='gmi_operator_runtime'
             AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option)
       OR p_request IS NULL OR p_owner IS NULL
       OR p_action IS DISTINCT FROM 'disable_preserve_data'
       OR p_reason IS DISTINCT FROM 'author_verified_request'
    THEN RAISE EXCEPTION 'Account disablement unavailable.'; END IF;
"""
DDL = """
CREATE TABLE gmi.account_disablement_operations (
    operation_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL,
    actor_sha256 text NOT NULL CHECK (actor_sha256 ~ '^[0-9a-f]{64}$'),
    action text NOT NULL CHECK (action='disable_preserve_data'),
    reason text NOT NULL CHECK (reason='author_verified_request'),
    outcome text NOT NULL CHECK (outcome IN
        ('disabled','repaired','already_disabled','not_found','rejected')),
    occurred_at timestamptz NOT NULL CHECK (isfinite(occurred_at)),
    disabled_at timestamptz CHECK (isfinite(disabled_at)),
    status_changed boolean NOT NULL,
    revoked_count integer NOT NULL CHECK (revoked_count BETWEEN 0 AND 10000),
    eligibility_changed boolean NOT NULL,
    CHECK ((outcome='disabled')=status_changed),
    CHECK ((outcome IN ('disabled','repaired','already_disabled'))=
        (disabled_at IS NOT NULL)),
    CHECK (outcome NOT IN ('not_found','rejected','already_disabled') OR
        (NOT status_changed AND revoked_count=0 AND NOT eligibility_changed)),
    CHECK (outcome <> 'repaired' OR revoked_count>0 OR eligibility_changed)
);
CREATE INDEX ix_account_disablement_owner ON
    gmi.account_disablement_operations(owner_user_id);
ALTER TABLE gmi.account_disablement_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.account_disablement_operations FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.account_disablement_operations FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.account_disablement_operations
    TO gmi_operator_function_owner;
CREATE POLICY account_disablement_select ON gmi.account_disablement_operations
    FOR SELECT TO gmi_operator_function_owner USING (true);
CREATE POLICY account_disablement_insert ON gmi.account_disablement_operations
    FOR INSERT TO gmi_operator_function_owner WITH CHECK (true);
"""
# Exact column privileges; UPDATE(singleton) is required by PostgreSQL FOR UPDATE,
# but the fixed function never changes control or any financial field.
GRANTS = {
    "users": (
        "user_id,role,status,created_at,updated_at,deleted_at",
        "status,updated_at",
    ),
    "application_sessions": (
        "session_id,user_id,created_at,revoked_at",
        "revoked_at,revocation_reason",
    ),
    "research_cost_control": ("singleton", "singleton"),
    "research_cost_owners": ("owner_user_id,eligible", "eligible"),
}
DISABLE = """
CREATE FUNCTION gmi.disable_account(p_request uuid,p_owner uuid,p_action text,
    p_reason text,p_valid_from timestamptz,p_valid_until timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $r4_disable$
DECLARE
    prior gmi.account_disablement_operations%ROWTYPE;
    account record;
    stamp timestamptz;
    count_sessions integer;
    changed_sessions integer := 0;
    changed_eligibility boolean := false;
    changed_status boolean := false;
    result text;
    disabled_time timestamptz;
    actor text := encode(sha256(convert_to(session_user::text,'UTF8')),'hex');
BEGIN
    __PRINCIPAL_GUARD__
    IF p_valid_from IS NULL OR p_valid_until IS NULL
       OR NOT isfinite(p_valid_from) OR NOT isfinite(p_valid_until)
       OR p_valid_until<=p_valid_from
       OR p_valid_until-p_valid_from>interval '30 minutes'
       OR clock_timestamp()<p_valid_from OR clock_timestamp()>=p_valid_until
    THEN RAISE EXCEPTION 'Account disablement window unavailable.'; END IF;
    -- Request serialization precedes the shared cost/user order. Hash collisions
    -- only serialize unrelated requests; the PK and full UUID comparison own identity.
    PERFORM pg_advisory_xact_lock(hashtextextended(p_request::text,18415));
    SELECT * INTO prior FROM gmi.account_disablement_operations
        WHERE operation_id=p_request;
    IF FOUND THEN
        IF prior.owner_user_id<>p_owner OR prior.action<>p_action
           OR prior.reason<>p_reason OR prior.actor_sha256<>actor
        THEN RAISE EXCEPTION 'Account disablement request conflict.'; END IF;
        RETURN (to_jsonb(prior)-'owner_user_id'-'actor_sha256'-'action'-'reason')
            || jsonb_build_object('replayed',true);
    END IF;
    -- Coordinate an absent control row with the existing configuration command.
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM owner_user_id FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner FOR UPDATE;
    SELECT user_id,role,status,created_at,updated_at,deleted_at INTO account
        FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    stamp:=clock_timestamp();
    IF stamp>=p_valid_until THEN
        RAISE EXCEPTION 'Account disablement window unavailable.';
    END IF;
    IF NOT FOUND THEN
        result:='not_found';
    ELSIF account.role<>'user' OR account.status NOT IN ('active','disabled')
        OR account.deleted_at IS NOT NULL THEN
        result:='rejected';
    ELSE
        SELECT count(*) INTO count_sessions FROM
            (SELECT session_id FROM gmi.application_sessions
             WHERE user_id=p_owner LIMIT 10001) bounded;
        IF count_sessions>10000 THEN
            RAISE EXCEPTION 'Account disablement session limit exceeded.';
        END IF;
        PERFORM session_id FROM gmi.application_sessions WHERE user_id=p_owner
            ORDER BY session_id FOR UPDATE;
        IF account.status='active' THEN
            disabled_time:=greatest(stamp,account.updated_at,account.created_at);
            UPDATE gmi.users SET status='disabled',updated_at=disabled_time
                WHERE user_id=p_owner;
            changed_status:=true;
        ELSE disabled_time:=account.updated_at;
        END IF;
        UPDATE gmi.application_sessions
            SET revoked_at=greatest(stamp,created_at),
                revocation_reason='author_account_disabled'
            WHERE user_id=p_owner AND revoked_at IS NULL;
        GET DIAGNOSTICS changed_sessions = ROW_COUNT;
        UPDATE gmi.research_cost_owners SET eligible=false
            WHERE owner_user_id=p_owner AND eligible;
        changed_eligibility:=FOUND;
        result:=CASE WHEN changed_status THEN 'disabled'
            WHEN changed_sessions>0 OR changed_eligibility THEN 'repaired'
            ELSE 'already_disabled' END;
    END IF;
    INSERT INTO gmi.account_disablement_operations VALUES
        (p_request,p_owner,actor,p_action,p_reason,result,stamp,disabled_time,
         changed_status,changed_sessions,changed_eligibility)
        RETURNING * INTO prior;
    RETURN (to_jsonb(prior)-'owner_user_id'-'actor_sha256'-'action'-'reason')
        || jsonb_build_object('replayed',false);
END;
$r4_disable$;
""".replace("__PRINCIPAL_GUARD__", PRINCIPAL_GUARD)

INSPECT = """
CREATE FUNCTION gmi.inspect_account_disablement(p_request uuid,p_owner uuid,
    p_action text,p_reason text)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $r4_inspect$
DECLARE
    prior gmi.account_disablement_operations%ROWTYPE;
    historical text := 'uncertain';
    account record;
    unrevoked integer;
    retained integer;
    eligible boolean;
BEGIN
    __PRINCIPAL_GUARD__
    SELECT * INTO prior FROM gmi.account_disablement_operations
        WHERE operation_id=p_request;
    IF FOUND THEN
        IF prior.owner_user_id=p_owner AND prior.action=p_action
           AND prior.reason=p_reason AND prior.actor_sha256=
               encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
        THEN historical:=prior.outcome;
        ELSE historical:='conflict';
        END IF;
    END IF;
    SELECT status,role,deleted_at INTO account FROM gmi.users WHERE user_id=p_owner;
    SELECT count(*),count(*) FILTER (WHERE revoked_at IS NULL)
        INTO retained,unrevoked FROM
        (SELECT revoked_at FROM gmi.application_sessions
         WHERE user_id=p_owner LIMIT 10001) bounded;
    SELECT o.eligible INTO eligible FROM gmi.research_cost_owners o
        WHERE owner_user_id=p_owner;
    RETURN jsonb_build_object('operation_id',p_request,'outcome','observed',
        'historical_outcome',historical,'invariants_satisfied',
        coalesce(account.status='disabled' AND account.role='user'
            AND account.deleted_at IS NULL AND retained<=10000
            AND unrevoked=0 AND NOT coalesce(eligible,false),false),
        'retained_sessions',retained,'unrevoked_sessions',unrevoked);
END;
$r4_inspect$;
""".replace("__PRINCIPAL_GUARD__", PRINCIPAL_GUARD)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.research_cost_revision() TO gmi_operator_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    for table, (read, write) in GRANTS.items():
        op.execute(
            f"GRANT SELECT({read}),UPDATE({write}) ON gmi.{table} "
            "TO gmi_operator_function_owner"
        )
        op.execute(
            f"CREATE POLICY r4_disablement_select ON gmi.{table} "
            "FOR SELECT TO gmi_operator_function_owner USING (true)"
        )
        op.execute(
            f"CREATE POLICY r4_disablement_update ON gmi.{table} "
            "FOR UPDATE TO gmi_operator_function_owner "
            "USING (true) WITH CHECK (true)"
        )
    op.execute("SET LOCAL ROLE gmi_operator_function_owner")
    for body, signature in ((DISABLE, DISABLE_SIGNATURE), (INSPECT, INSPECT_SIGNATURE)):
        op.execute(body)
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO gmi_operator_runtime")
    op.execute("SET LOCAL ROLE gmi_schema_owner")


def downgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_operator_function_owner")
    op.execute("""DO $guard$ BEGIN
        IF EXISTS (SELECT 1 FROM gmi.account_disablement_operations) THEN
            RAISE EXCEPTION 'Retained disablement history prevents downgrade.';
        END IF;
    END $guard$""")
    op.execute(f"DROP FUNCTION {DISABLE_SIGNATURE}")
    op.execute(f"DROP FUNCTION {INSPECT_SIGNATURE}")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION gmi.research_cost_revision() "
        "FROM gmi_operator_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    for table, (read, write) in GRANTS.items():
        op.execute(f"DROP POLICY r4_disablement_select ON gmi.{table}")
        op.execute(f"DROP POLICY r4_disablement_update ON gmi.{table}")
        op.execute(
            f"REVOKE SELECT({read}),UPDATE({write}) ON gmi.{table} "
            "FROM gmi_operator_function_owner"
        )
    op.execute("DROP TABLE gmi.account_disablement_operations")
