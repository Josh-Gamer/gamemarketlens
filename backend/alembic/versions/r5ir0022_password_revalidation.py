"""Independent on-demand password observations; adoption is explicit and atomic."""

import runpy
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "r5ir0022"
down_revision: str | Sequence[str] | None = "r5su0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "password_revalidation_policy",
    "password_revalidation_budget",
    "password_revalidation_requests",
    "password_revalidation_observations",
)
DDL = """
CREATE TABLE gmi.password_revalidation_policy (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    required boolean NOT NULL DEFAULT false,
    client_id text, connection_name text, owners uuid[],
    daily_users integer CHECK(daily_users BETWEEN 1 AND 1000),
    daily_tokens integer CHECK(daily_tokens BETWEEN 1 AND 24),
    request_id uuid UNIQUE,
    CHECK(NOT required OR (client_id IS NOT NULL AND connection_name IS NOT NULL
        AND owners IS NOT NULL AND cardinality(owners) BETWEEN 1 AND 10
        AND daily_users IS NOT NULL
        AND daily_tokens IS NOT NULL AND request_id IS NOT NULL))
);
INSERT INTO gmi.password_revalidation_policy(singleton) VALUES(1);
CREATE TABLE gmi.password_revalidation_budget (
    day date PRIMARY KEY,
    user_count integer NOT NULL DEFAULT 0 CHECK(user_count BETWEEN 0 AND 1000),
    token_count integer NOT NULL DEFAULT 0 CHECK(token_count BETWEEN 0 AND 24),
    next_user_at timestamptz NOT NULL,
    next_token_at timestamptz NOT NULL
);
CREATE TABLE gmi.password_revalidation_requests (
    request_id uuid PRIMARY KEY,
    external_identity_id uuid NOT NULL
        REFERENCES gmi.external_identities(external_identity_id),
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    policy_request_id uuid NOT NULL,
    started_at timestamptz NOT NULL CHECK(isfinite(started_at)),
    deadline timestamptz NOT NULL CHECK(deadline=started_at+interval '10 seconds'),
    valid_until timestamptz NOT NULL
        CHECK(valid_until=started_at+interval '600 seconds'),
    token_permitted boolean NOT NULL DEFAULT false,
    user_permitted boolean NOT NULL DEFAULT false,
    received_at timestamptz,
    decision_at timestamptz,
    confirmed_at timestamptz,
    reset_value numeric,
    digest bytea CHECK(digest IS NULL OR octet_length(digest)=32),
    outcome text NOT NULL DEFAULT 'unknown'
        CHECK(outcome IN ('unknown','observed','regressed','unavailable'))
);
CREATE INDEX ix_revalidation_identity ON
    gmi.password_revalidation_requests(external_identity_id,started_at);
CREATE TABLE gmi.password_revalidation_observations (
    external_identity_id uuid PRIMARY KEY
        REFERENCES gmi.external_identities(external_identity_id),
    request_id uuid NOT NULL UNIQUE
        REFERENCES gmi.password_revalidation_requests(request_id),
    reset_value numeric NOT NULL CHECK(reset_value>=0),
    valid_until timestamptz NOT NULL CHECK(isfinite(valid_until))
);
"""

FUNCTIONS = """
CREATE FUNCTION gmi.password_revalidation_state() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $ir$
    SELECT jsonb_build_object('required',required,'client_id',client_id,
        'connection_name',connection_name,'owners',owners,'daily_users',daily_users,
        'daily_tokens',daily_tokens,'request_id',request_id)
    FROM gmi.password_revalidation_policy WHERE singleton=1
$ir$;

CREATE FUNCTION gmi.password_revalidation_guard(p_owner uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE stamp timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_policy
        WHERE singleton=1 AND NOT required)
    THEN RETURN true; END IF;
    stamp:=clock_timestamp();
    IF NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_policy p
        JOIN gmi.external_identities i ON i.user_id=p_owner
        JOIN gmi.password_security_policy s ON s.issuer=i.issuer AND s.singleton=1
        JOIN gmi.password_revalidation_observations o USING(external_identity_id)
        JOIN gmi.password_revalidation_requests r ON r.request_id=o.request_id
        WHERE p.singleton=1 AND p_owner=ANY(p.owners)
            AND r.policy_request_id=p.request_id AND r.outcome='observed'
            AND r.confirmed_at IS NOT NULL AND r.confirmed_at<=stamp
            AND r.started_at<=stamp AND o.valid_until>stamp
            AND r.valid_until=o.valid_until)
    THEN RAISE EXCEPTION 'Password safety verification unavailable.'
        USING ERRCODE='P0002';
    END IF;
    RETURN true;
END $ir$;

CREATE FUNCTION gmi.claim_password_revalidation(
    p_owner uuid,p_request uuid,p_client text,p_session uuid,p_digest bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE p gmi.password_revalidation_policy%ROWTYPE;
    i record; stamp timestamptz; checked timestamptz; prior uuid;
BEGIN
__REVALIDATION_PRINCIPAL__
    stamp:=clock_timestamp();
    PERFORM gmi.password_policy_lock();
    -- This finite tenant-wide mutex deliberately admits only one HTTP task.
    PERFORM pg_advisory_xact_lock(18417,22);
    SELECT * INTO p FROM gmi.password_revalidation_policy WHERE singleton=1;
    IF NOT FOUND THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF NOT p.required THEN RETURN jsonb_build_object('outcome','disabled'); END IF;
    IF p_client IS DISTINCT FROM p.client_id OR p_request IS NULL
        OR p_owner IS NULL OR NOT p_owner=ANY(p.owners)
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF (p_session IS NOT NULL OR p_digest IS NOT NULL) AND
        NOT gmi.password_session_basis_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','invalid_session'); END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner AND status='active'
        AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    SELECT external_identity_id,user_id,issuer,subject INTO i
        FROM gmi.external_identities WHERE user_id=p_owner
        AND issuer=(SELECT issuer FROM gmi.password_security_policy WHERE singleton=1);
    IF NOT FOUND OR (SELECT count(*) FROM gmi.external_identities
        WHERE user_id=p_owner)<>1
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    checked:=clock_timestamp();
    IF checked>=stamp+interval '10 seconds'
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_observations o
        JOIN gmi.password_revalidation_requests r USING(request_id)
        WHERE o.external_identity_id=i.external_identity_id AND o.valid_until>checked
            AND r.confirmed_at IS NOT NULL AND r.confirmed_at<=checked
            AND r.policy_request_id=p.request_id AND r.outcome='observed')
    THEN RETURN jsonb_build_object('outcome','fresh'); END IF;
    -- An uncertain completion can be reconciled without another provider request.
    SELECT r.request_id INTO prior FROM gmi.password_revalidation_observations o
        JOIN gmi.password_revalidation_requests r USING(request_id)
        WHERE o.external_identity_id=i.external_identity_id AND o.valid_until>checked
            AND r.confirmed_at IS NULL AND r.policy_request_id=p.request_id
            AND r.outcome='observed';
    IF FOUND THEN
        RETURN jsonb_build_object('outcome','confirm','request_id',prior);
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
        WHERE deadline+interval '5 seconds'>checked)
        OR EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
            WHERE request_id=p_request)
    THEN RETURN jsonb_build_object('outcome','busy'); END IF;
    INSERT INTO gmi.password_revalidation_requests(
        request_id,external_identity_id,owner_user_id,policy_request_id,
        started_at,deadline,valid_until)
        VALUES(p_request,i.external_identity_id,p_owner,p.request_id,
            stamp,stamp+interval '10 seconds',stamp+interval '600 seconds');
    RETURN jsonb_build_object('outcome','claimed','subject',i.subject,
        'issuer',i.issuer,'started_at',stamp,'deadline',stamp+interval '10 seconds',
        'valid_until',stamp+interval '600 seconds');
END $ir$;

CREATE FUNCTION gmi.permit_password_revalidation(p_request uuid,p_kind text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE r gmi.password_revalidation_requests%ROWTYPE;
    p gmi.password_revalidation_policy%ROWTYPE;
    b gmi.password_revalidation_budget%ROWTYPE; stamp timestamptz; today date;
BEGIN
__REVALIDATION_PRINCIPAL__
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18417,22);
    SELECT * INTO r FROM gmi.password_revalidation_requests
        WHERE request_id=p_request FOR UPDATE;
    SELECT * INTO p FROM gmi.password_revalidation_policy WHERE singleton=1;
    stamp:=clock_timestamp(); today:=(stamp AT TIME ZONE 'UTC')::date;
    IF r.request_id IS NULL OR NOT p.required OR r.policy_request_id<>p.request_id
        OR r.deadline<=stamp OR r.outcome<>'unknown' OR p_kind NOT IN ('token','user')
        OR p_kind IS NULL
    THEN RETURN false; END IF;
    INSERT INTO gmi.password_revalidation_budget(day,next_user_at,next_token_at)
        VALUES(today,stamp,stamp) ON CONFLICT DO NOTHING;
    SELECT * INTO b FROM gmi.password_revalidation_budget WHERE day=today FOR UPDATE;
    stamp:=clock_timestamp();
    IF r.deadline<=stamp THEN RETURN false; END IF;
    IF p_kind='token' THEN
        IF r.token_permitted OR b.token_count>=p.daily_tokens OR b.next_token_at>stamp
        THEN RETURN false; END IF;
        UPDATE gmi.password_revalidation_budget SET token_count=token_count+1,
            next_token_at=stamp+interval '10 seconds' WHERE day=today;
        UPDATE gmi.password_revalidation_requests SET token_permitted=true
            WHERE request_id=p_request;
    ELSE
        IF r.user_permitted OR b.user_count>=p.daily_users OR b.next_user_at>stamp
        THEN RETURN false; END IF;
        UPDATE gmi.password_revalidation_budget SET user_count=user_count+1,
            next_user_at=stamp+interval '1 second' WHERE day=today;
        UPDATE gmi.password_revalidation_requests SET user_permitted=true
            WHERE request_id=p_request;
    END IF;
    RETURN true;
END $ir$;

CREATE FUNCTION gmi.complete_password_revalidation(p_request uuid,p_reset text,
    p_value numeric,p_cutoff bigint,p_received timestamptz,p_digest bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE r gmi.password_revalidation_requests%ROWTYPE;
    stamp timestamptz; previous numeric; p gmi.password_revalidation_policy%ROWTYPE;
BEGIN
__REVALIDATION_PRINCIPAL__
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18417,22);
    SELECT * INTO r FROM gmi.password_revalidation_requests WHERE request_id=p_request;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=r.owner_user_id AND status='active'
        AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO p FROM gmi.password_revalidation_policy WHERE singleton=1;
    stamp:=clock_timestamp();
    IF NOT p.required OR r.policy_request_id<>p.request_id OR NOT r.user_permitted
        OR r.deadline<=stamp OR r.valid_until<=stamp OR r.outcome<>'unknown'
        OR p_value IS NULL OR p_value<0 OR p_value>extract(epoch FROM p_received)
        OR p_cutoff IS NULL OR p_cutoff<>ceil(p_value)
        OR p_received IS NULL OR NOT isfinite(p_received)
        OR p_received<r.started_at OR p_received>stamp
        OR p_reset IS NULL OR octet_length(p_reset)>40
        OR p_digest IS NULL OR octet_length(p_digest)<>32
        OR NOT EXISTS(SELECT 1 FROM gmi.external_identities i
            JOIN gmi.password_security_policy s ON s.issuer=i.issuer
            WHERE i.external_identity_id=r.external_identity_id
                AND i.user_id=r.owner_user_id AND s.singleton=1)
        OR (SELECT count(*) FROM gmi.external_identities
            WHERE user_id=r.owner_user_id)<>1
    THEN RETURN false; END IF;
    SELECT reset_value INTO previous FROM gmi.owner_password_security
        WHERE owner_user_id=r.owner_user_id;
    IF p_value<previous OR EXISTS(SELECT 1 FROM gmi.password_revalidation_observations
        WHERE external_identity_id=r.external_identity_id AND reset_value>p_value)
    THEN
        UPDATE gmi.password_revalidation_requests SET outcome='regressed',
            decision_at=stamp,received_at=p_received,reset_value=p_value,digest=p_digest
            WHERE request_id=p_request;
        RETURN false;
    END IF;
    INSERT INTO gmi.owner_password_security
        VALUES(r.owner_user_id,p_value,p_reset,p_cutoff,stamp)
        ON CONFLICT(owner_user_id) DO UPDATE SET reset_value=EXCLUDED.reset_value,
            reset_text=EXCLUDED.reset_text,cutoff_second=EXCLUDED.cutoff_second,
            decision_at=EXCLUDED.decision_at
        WHERE gmi.owner_password_security.reset_value<EXCLUDED.reset_value;
    INSERT INTO gmi.password_revalidation_observations
        VALUES(r.external_identity_id,p_request,p_value,r.valid_until)
        ON CONFLICT(external_identity_id) DO UPDATE SET request_id=EXCLUDED.request_id,
            reset_value=EXCLUDED.reset_value,valid_until=EXCLUDED.valid_until;
    UPDATE gmi.password_revalidation_requests SET outcome='observed',
        decision_at=stamp,received_at=p_received,reset_value=p_value,digest=p_digest
        WHERE request_id=p_request;
    RETURN true;
END $ir$;

CREATE FUNCTION gmi.confirm_password_revalidation(p_request uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE r gmi.password_revalidation_requests%ROWTYPE; stamp timestamptz;
BEGIN
__REVALIDATION_PRINCIPAL__
    PERFORM gmi.password_policy_lock();
    SELECT * INTO r FROM gmi.password_revalidation_requests WHERE request_id=p_request;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=r.owner_user_id AND status='active'
        AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    stamp:=clock_timestamp();
    IF r.outcome<>'observed' OR r.valid_until<=stamp OR NOT EXISTS(
        SELECT 1 FROM gmi.password_revalidation_policy
        WHERE required AND request_id=r.policy_request_id)
        OR NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_observations
            WHERE request_id=p_request AND valid_until>stamp)
        OR EXISTS(SELECT 1 FROM gmi.owner_password_security
            WHERE owner_user_id=r.owner_user_id AND reset_value>r.reset_value)
    THEN RETURN false; END IF;
    UPDATE gmi.password_revalidation_requests
        SET confirmed_at=coalesce(confirmed_at,stamp)
        WHERE request_id=p_request;
    RETURN true;
END $ir$;

CREATE FUNCTION gmi.password_logout_state(p_owner uuid,p_session uuid,p_digest bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
DECLARE s gmi.application_sessions%ROWTYPE; e gmi.password_session_evidence%ROWTYPE;
BEGIN
    IF NOT gmi.password_session_basis_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    SELECT * INTO s FROM gmi.application_sessions WHERE session_id=p_session;
    SELECT * INTO e FROM gmi.password_session_evidence WHERE session_id=p_session;
    RETURN jsonb_build_object('outcome','available','user_id',s.user_id,
        'session_id',s.session_id,'last_seen_at',s.last_seen_at,
        'idle_expires_at',s.idle_expires_at,'timestamps_updated',false,
        'policy_version',e.policy_version,'database_checked_at',clock_timestamp());
END $ir$;
"""

PRINCIPAL = """
    IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolcanlogin
        AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls))
        OR (SELECT count(*) FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles
            WHERE rolname=session_user))<>1
        OR NOT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles c ON c.oid=m.roleid
            JOIN pg_roles u ON u.oid=m.member WHERE u.rolname=session_user
            AND c.rolname='gmi_password_revalidation_runtime' AND m.inherit_option
            AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Password revalidation principal rejected.'; END IF;
"""

GRANTS = {
    "password_revalidation_state()": (
        "gmi_auth_runtime,gmi_preauth_runtime,gmi_authenticated_runtime,"
        "gmi_operator_runtime,gmi_password_revalidation_runtime"
    ),
    "password_revalidation_guard(uuid)": "gmi_auth_function_owner",
    "password_session_basis_guard(uuid,uuid,bytea,timestamptz)": (
        "gmi_auth_function_owner"
    ),
    "claim_password_revalidation(uuid,uuid,text,uuid,bytea)": (
        "gmi_password_revalidation_runtime"
    ),
    "permit_password_revalidation(uuid,text)": "gmi_password_revalidation_runtime",
    "complete_password_revalidation(uuid,text,numeric,bigint,timestamptz,bytea)": (
        "gmi_password_revalidation_runtime"
    ),
    "confirm_password_revalidation(uuid)": "gmi_password_revalidation_runtime",
    "password_logout_state(uuid,uuid,bytea)": "gmi_auth_runtime",
}


def _replace(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Frozen revalidation predecessor is ambiguous.")
    return source.replace(old, new, 1)


def upgrade() -> None:
    root = Path(__file__).parent
    base = runpy.run_path(str(root / "r5ps0017_password_session_safety.py"))
    usability = runpy.run_path(str(root / "r5su0021_research_session_usability.py"))
    cost = runpy.run_path(str(root / "r1lm0018_gpt6_luna_policy_transition.py"))
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""
DO $roles$ BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_roles
        WHERE rolname='gmi_password_revalidation_runtime'
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls))
        OR EXISTS(SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles
            WHERE rolname='gmi_password_revalidation_runtime'))
    THEN RAISE EXCEPTION 'Revalidation role prerequisite rejected.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_security_policy
        WHERE version<>'r5-fresh-auth-300-v1')
    THEN RAISE EXCEPTION 'Migration requires the untransitioned V1 policy.'; END IF;
END $roles$;
""")
    op.execute(DDL)
    op.execute("GRANT USAGE ON SCHEMA gmi TO gmi_password_revalidation_runtime")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(
            f"GRANT SELECT,INSERT,UPDATE ON gmi.{table} TO gmi_password_function_owner"
        )
        op.execute(
            f"CREATE POLICY independent_owner ON gmi.{table} "
            "TO gmi_password_function_owner USING(true) WITH CHECK(true)"
        )
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    guard, _, insertion, _, _ = usability["_security_functions"](base["FUNCTIONS"])
    core = _replace(
        guard, "gmi.password_session_guard(", "gmi.password_session_basis_guard("
    )
    op.execute(core)
    op.execute(FUNCTIONS.replace("__REVALIDATION_PRINCIPAL__", PRINCIPAL))
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.password_session_guard(p_owner uuid,p_session uuid,
    p_digest bytea,p_deadline timestamptz) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
BEGIN
    IF NOT gmi.password_session_basis_guard(p_owner,p_session,p_digest,p_deadline)
    THEN RETURN false; END IF;
    RETURN gmi.password_revalidation_guard(p_owner);
END $ir$;
""")
    insertion = _replace(
        insertion,
        "    stamp:=clock_timestamp();",
        "    PERFORM gmi.password_revalidation_guard(NEW.user_id);\n"
        "    stamp:=clock_timestamp();",
    )
    op.execute(insertion)
    for signature, roles in GRANTS.items():
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {roles}")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    logout = next(
        s
        for s in base["_amended_functions"]()
        if "FUNCTION gmi.revoke_current_application_session(" in s
    )
    op.execute(
        _replace(
            logout, "gmi.password_session_guard(", "gmi.password_session_basis_guard("
        )
    )
    transition = usability["TRANSITION"].split(
        "\nCREATE FUNCTION gmi.inspect_research_session_policy", 1
    )[0]
    transition = _replace(
        transition,
        "gmi.transition_research_session_policy(",
        "gmi.adopt_password_revalidation(",
    )
    transition = _replace(
        transition,
        "p_connection text,p_origin text)",
        "p_connection text,p_origin text,p_client text,p_name text,"
        "p_owners uuid[],p_users integer,p_tokens integer)",
    )
    transition = _replace(transition, "<>'r5su0021'", "<>'r5ir0022'")
    transition = _replace(
        transition,
        "    SELECT * INTO prior FROM gmi.session_policy_transition WHERE singleton=1;",
        """
    IF p_client IS NULL OR p_client !~ '^[A-Za-z0-9_-]{1,128}$'
        OR p_name IS NULL OR p_name !~ '^[A-Za-z0-9_-]{1,128}$'
        OR p_owners IS NULL OR cardinality(p_owners) NOT BETWEEN 1 AND 10
        OR p_users IS NULL OR p_users NOT BETWEEN 1 AND 1000
        OR p_tokens IS NULL OR p_tokens NOT BETWEEN 1 AND 24
        OR (SELECT count(DISTINCT u) FROM unnest(p_owners) u)<>cardinality(p_owners)
    THEN RAISE EXCEPTION 'Revalidation adoption configuration rejected.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_policy WHERE required AND
        (request_id IS DISTINCT FROM p_request OR client_id IS DISTINCT FROM p_client
        OR connection_name IS DISTINCT FROM p_name OR owners IS DISTINCT FROM p_owners
        OR daily_users IS DISTINCT FROM p_users
        OR daily_tokens IS DISTINCT FROM p_tokens))
    THEN RAISE EXCEPTION 'Revalidation adoption conflict.'; END IF;
    SELECT * INTO prior FROM gmi.session_policy_transition WHERE singleton=1;""",
    )
    transition = _replace(
        transition,
        "    UPDATE gmi.password_security_policy "
        "SET version=p_target WHERE singleton=1;",
        """
    UPDATE gmi.password_revalidation_policy SET required=true,client_id=p_client,
        connection_name=p_name,owners=p_owners,daily_users=p_users,daily_tokens=p_tokens,
        request_id=p_request WHERE singleton=1;
    UPDATE gmi.password_security_policy SET version=p_target WHERE singleton=1;""",
    )
    op.execute(transition.replace("__OPERATOR_GUARD__", cost["OPERATOR_GUARD"]))
    signature = (
        "adopt_password_revalidation(uuid,text,text,text,text,text,"
        "text,text,text,uuid[],integer,integer)"
    )
    op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime")
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.transition_research_session_policy(p_request uuid,
    p_expected text,p_target text,p_issuer text,p_tenant text,
    p_connection text,p_origin text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ir$
BEGIN RAISE EXCEPTION 'Independent revalidation adoption is required.'; END $ir$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(
        "GRANT SELECT,UPDATE ON gmi.password_revalidation_policy "
        "TO gmi_auth_function_owner"
    )
    op.execute(
        "CREATE POLICY independent_adoption ON gmi.password_revalidation_policy "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    raise RuntimeError("Independent password safety requires closed forward repair.")
