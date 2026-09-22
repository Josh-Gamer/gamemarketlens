"""R5 default-inactive password notification and bounded session candidate.

Revision r5ps0017; sole predecessor r4it0016. No production activation.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "r5ps0017"
down_revision: str | Sequence[str] | None = "r4it0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "password_security_policy",
    "owner_password_security",
    "password_change_receipts",
    "password_auth_attempts",
    "password_session_evidence",
    "password_cost_bindings",
)
DDL = """
CREATE TABLE gmi.password_security_policy (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    version text NOT NULL CHECK(version='r5-fresh-auth-300-v1'),
    active boolean NOT NULL DEFAULT false,
    issuer text, tenant text, connection_id text, target_origin text,
    activated_at timestamptz,
    CHECK (NOT active OR (issuer IS NOT NULL AND tenant IS NOT NULL
        AND connection_id IS NOT NULL AND target_origin IS NOT NULL
        AND activated_at IS NOT NULL))
);
INSERT INTO gmi.password_security_policy(singleton,version)
    VALUES(1,'r5-fresh-auth-300-v1');
CREATE TABLE gmi.owner_password_security (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id),
    reset_value numeric NOT NULL CHECK(reset_value>=0),
    reset_text text NOT NULL CHECK(octet_length(reset_text)<=40),
    cutoff_second bigint NOT NULL CHECK(cutoff_second>=reset_value),
    decision_at timestamptz NOT NULL
);
CREATE TABLE gmi.password_change_receipts (
    namespace text NOT NULL CHECK(namespace='auth0-post-change-password-v1'),
    delivery_id uuid NOT NULL,
    digest bytea NOT NULL CHECK(octet_length(digest)=32),
    owner_user_id uuid REFERENCES gmi.users(user_id),
    reset_text text CHECK(octet_length(reset_text)<=40),
    sent_at timestamptz NOT NULL, received_at timestamptz NOT NULL,
    decision_at timestamptz NOT NULL,
    outcome text NOT NULL CHECK(outcome IN ('applied','stale','unorderable',
        'unknown_identity','account_unavailable')),
    PRIMARY KEY(namespace,delivery_id)
);
CREATE INDEX ix_password_receipts_owner ON gmi.password_change_receipts(owner_user_id);
CREATE TABLE gmi.password_auth_attempts (
    authorization_attempt_id uuid PRIMARY KEY
        REFERENCES gmi.oidc_authorization_attempts(authorization_attempt_id)
        ON DELETE CASCADE,
    fresh_requested boolean NOT NULL,
    auth_time bigint, issued_at bigint, session_id uuid UNIQUE,
    CHECK(auth_time IS NULL OR auth_time>=0),
    CHECK(issued_at IS NULL OR issued_at>=auth_time),
    CHECK((auth_time IS NULL)=(session_id IS NULL))
);
CREATE TABLE gmi.password_session_evidence (
    session_id uuid PRIMARY KEY REFERENCES gmi.application_sessions(session_id),
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    -- Retain the immutable attempt identifier after ordinary attempt cleanup.
    authorization_attempt_id uuid NOT NULL UNIQUE,
    auth_time bigint NOT NULL CHECK(auth_time>=0),
    issued_at bigint NOT NULL CHECK(issued_at>=auth_time),
    policy_version text NOT NULL CHECK(policy_version='r5-fresh-auth-300-v1'),
    deadline timestamptz NOT NULL,
    CHECK(deadline<=to_timestamp(auth_time)+interval '300 seconds')
);
CREATE TABLE gmi.password_cost_bindings (
    operation_id uuid PRIMARY KEY REFERENCES gmi.research_cost_operations(operation_id),
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    session_id uuid NOT NULL REFERENCES gmi.application_sessions(session_id),
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    policy_version text NOT NULL CHECK(policy_version='r5-fresh-auth-300-v1'),
    deadline timestamptz NOT NULL
);
"""
FUNCTIONS = """
CREATE FUNCTION gmi.password_policy_lock() RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
BEGIN
    PERFORM pg_advisory_xact_lock_shared(18417,1);
    RETURN (SELECT active FROM gmi.password_security_policy WHERE singleton=1);
END $r5$;

CREATE FUNCTION gmi.password_policy_state() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
    SELECT jsonb_build_object('active',active,'version',version,'issuer',issuer,
        'tenant',tenant,'connection_id',connection_id,'target_origin',target_origin)
    FROM gmi.password_security_policy WHERE singleton=1
$r5$;

CREATE FUNCTION gmi.configure_password_security(p_issuer text,p_tenant text,
    p_connection text,p_target text,p_activate boolean) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE prior gmi.password_security_policy%ROWTYPE;
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user
        AND rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls))
        OR (SELECT count(*) FROM pg_auth_members m
            JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname IN(session_user,'gmi_operator_runtime'))<>1
        OR NOT EXISTS(SELECT 1 FROM pg_auth_members m
            JOIN pg_roles r ON r.oid=m.member JOIN pg_roles c ON c.oid=m.roleid
            WHERE r.rolname=session_user AND c.rolname='gmi_operator_runtime'
                AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option)
        OR p_issuer IS NULL OR p_tenant IS NULL OR p_connection IS NULL
        OR p_target IS NULL OR p_activate IS NULL
        OR length(p_issuer)>2048 OR length(p_target)>2048
        OR length(p_tenant) NOT BETWEEN 1 AND 128
        OR length(p_connection) NOT BETWEEN 1 AND 128
        OR p_issuer !~ '^https://[^/?#@]+/$'
        OR p_target !~ '^https://[^/?#@]+$'
    THEN RAISE EXCEPTION 'Password policy configuration rejected.'; END IF;
    PERFORM pg_advisory_xact_lock(18417,1);
    SELECT * INTO prior FROM gmi.password_security_policy WHERE singleton=1 FOR UPDATE;
    IF prior.active AND (NOT p_activate OR prior.issuer<>p_issuer
        OR prior.tenant<>p_tenant OR prior.connection_id<>p_connection
        OR prior.target_origin<>p_target)
    THEN RAISE EXCEPTION 'Password policy cannot be downgraded.'; END IF;
    UPDATE gmi.password_security_policy SET issuer=p_issuer,tenant=p_tenant,
        connection_id=p_connection,target_origin=p_target,active=p_activate,
        activated_at=CASE WHEN p_activate THEN coalesce(activated_at,clock_timestamp())
                          ELSE NULL END WHERE singleton=1;
    RETURN true;
END $r5$;

CREATE FUNCTION gmi.mark_password_auth_attempt(p_attempt uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM authorization_attempt_id FROM gmi.oidc_authorization_attempts
        WHERE authorization_attempt_id=p_attempt AND consumed_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO gmi.password_auth_attempts(authorization_attempt_id,fresh_requested)
        VALUES(p_attempt,true) ON CONFLICT DO NOTHING;
    RETURN true;
END $r5$;

CREATE FUNCTION gmi.prepare_password_authentication(p_attempt uuid,p_auth bigint,
    p_iat bigint,p_session uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE attempt gmi.oidc_authorization_attempts%ROWTYPE; stamp timestamptz;
BEGIN
    IF NOT gmi.password_policy_lock() THEN RETURN false; END IF;
    SELECT authorization_attempt_id,provider_issuer,created_at,consumed_at,
        completed_at,failed_at
        INTO attempt.authorization_attempt_id,attempt.provider_issuer,
             attempt.created_at,attempt.consumed_at,attempt.completed_at,attempt.failed_at
        FROM gmi.oidc_authorization_attempts
        WHERE authorization_attempt_id=p_attempt FOR UPDATE;
    stamp:=clock_timestamp();
    IF attempt.authorization_attempt_id IS NULL OR attempt.consumed_at IS NULL
        OR attempt.provider_issuer IS DISTINCT FROM
            (SELECT issuer FROM gmi.password_security_policy WHERE singleton=1)
        OR attempt.completed_at IS NOT NULL OR attempt.failed_at IS NOT NULL
        OR p_auth IS NULL OR p_iat IS NULL OR p_session IS NULL
        OR p_auth<floor(extract(epoch FROM attempt.created_at))-60
        OR p_auth>p_iat OR p_auth>extract(epoch FROM stamp)+60
        OR p_iat>extract(epoch FROM stamp)+60
        OR to_timestamp(p_auth)+interval '300 seconds'<=stamp
        OR NOT EXISTS (SELECT 1 FROM gmi.password_auth_attempts
            WHERE authorization_attempt_id=p_attempt AND fresh_requested)
    THEN RETURN false; END IF;
    UPDATE gmi.password_auth_attempts SET auth_time=p_auth,issued_at=p_iat,
        session_id=p_session WHERE authorization_attempt_id=p_attempt
        AND (session_id IS NULL OR (session_id=p_session AND auth_time=p_auth
            AND issued_at=p_iat));
    RETURN FOUND;
END $r5$;

CREATE FUNCTION gmi.password_issue_guard(p_attempt uuid,p_session uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
BEGIN
    IF NOT gmi.password_policy_lock() THEN RETURN true; END IF;
    RETURN EXISTS(SELECT 1 FROM gmi.password_auth_attempts a
        WHERE a.authorization_attempt_id=p_attempt AND a.session_id=p_session
          AND a.fresh_requested AND a.auth_time IS NOT NULL
          AND to_timestamp(a.auth_time)+interval '300 seconds'>clock_timestamp());
END $r5$;

CREATE FUNCTION gmi.password_session_guard(p_owner uuid,p_session uuid,p_digest bytea,
    p_deadline timestamptz) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE account gmi.users%ROWTYPE; sess gmi.application_sessions%ROWTYPE;
    evidence gmi.password_session_evidence%ROWTYPE; cutoff bigint; stamp timestamptz;
BEGIN
    IF NOT gmi.password_policy_lock() THEN RETURN true; END IF;
    IF p_owner IS NULL OR p_session IS NULL OR p_digest IS NULL
        OR octet_length(p_digest)<>32 THEN RETURN false; END IF;
    SELECT * INTO account FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO sess FROM gmi.application_sessions
        WHERE session_id=p_session AND user_id=p_owner FOR UPDATE;
    SELECT * INTO evidence FROM gmi.password_session_evidence
        WHERE session_id=p_session;
    SELECT cutoff_second INTO cutoff FROM gmi.owner_password_security
        WHERE owner_user_id=p_owner;
    stamp:=clock_timestamp();
    RETURN coalesce(account.status='active' AND account.deleted_at IS NULL
        AND sess.session_token_hash=p_digest AND sess.revoked_at IS NULL
        AND sess.idle_expires_at>stamp AND sess.absolute_expires_at>stamp
        AND evidence.owner_user_id=p_owner AND evidence.deadline>stamp
        AND evidence.policy_version='r5-fresh-auth-300-v1'
        AND (p_deadline IS NULL OR p_deadline=evidence.deadline)
        AND (cutoff IS NULL OR evidence.auth_time>cutoff)
        AND EXISTS(SELECT 1 FROM gmi.external_identities i WHERE i.user_id=p_owner
            AND i.issuer=(SELECT issuer FROM gmi.password_security_policy
                WHERE singleton=1)),false);
END $r5$;

CREATE FUNCTION gmi.password_business_guard(p_owner uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
BEGIN
    IF NOT gmi.password_policy_lock() THEN RETURN true; END IF;
    IF NULLIF(current_setting('app.password_deadline',true),'') IS NULL
        OR current_setting('app.password_policy_version',true)
            IS DISTINCT FROM 'r5-fresh-auth-300-v1'
    THEN RETURN false; END IF;
    RETURN gmi.password_session_guard(
        p_owner,
        NULLIF(current_setting('app.password_session_id',true),'')::uuid,
        decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
        NULLIF(current_setting('app.password_deadline',true),'')::timestamptz);
END $r5$;

CREATE FUNCTION gmi.password_session_insert() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE basis gmi.password_auth_attempts%ROWTYPE; cutoff bigint; stamp timestamptz;
BEGIN
    IF NOT gmi.password_policy_lock() THEN RETURN NEW; END IF;
    SELECT * INTO basis FROM gmi.password_auth_attempts WHERE session_id=NEW.session_id;
    PERFORM user_id FROM gmi.users WHERE user_id=NEW.user_id AND status='active'
        AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Session authentication required.'; END IF;
    SELECT cutoff_second INTO cutoff FROM gmi.owner_password_security
        WHERE owner_user_id=NEW.user_id;
    stamp:=clock_timestamp();
    IF basis.auth_time IS NULL OR NOT basis.fresh_requested
        OR (cutoff IS NOT NULL AND basis.auth_time<=cutoff)
        OR to_timestamp(basis.auth_time)+interval '300 seconds'<=stamp
    THEN RAISE EXCEPTION 'Session authentication required.'; END IF;
    NEW.absolute_expires_at:=least(NEW.absolute_expires_at,
        to_timestamp(basis.auth_time)+interval '300 seconds');
    NEW.idle_expires_at:=least(NEW.idle_expires_at,NEW.absolute_expires_at);
    RETURN NEW;
END $r5$;

CREATE FUNCTION gmi.password_session_record() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
BEGIN
    IF gmi.password_policy_lock() THEN
        INSERT INTO gmi.password_session_evidence(session_id,owner_user_id,
            authorization_attempt_id,auth_time,issued_at,policy_version,deadline)
        SELECT NEW.session_id,NEW.user_id,a.authorization_attempt_id,a.auth_time,
            a.issued_at,'r5-fresh-auth-300-v1',NEW.absolute_expires_at
        FROM gmi.password_auth_attempts a WHERE a.session_id=NEW.session_id;
        IF NOT FOUND THEN RAISE EXCEPTION 'Session authentication required.'; END IF;
    END IF;
    RETURN NEW;
END $r5$;

CREATE FUNCTION gmi.password_session_update() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE deadline timestamptz;
BEGIN
    IF gmi.password_policy_lock() THEN
        SELECT e.deadline INTO deadline FROM gmi.password_session_evidence e
            WHERE e.session_id=OLD.session_id;
        IF NEW.absolute_expires_at<>OLD.absolute_expires_at
            OR NEW.user_id<>OLD.user_id OR NEW.created_at<>OLD.created_at
            OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS NULL)
            OR (NEW.revoked_at IS NULL AND
                (deadline IS NULL OR deadline<=clock_timestamp()))
        THEN RAISE EXCEPTION 'Session authentication required.'; END IF;
    END IF;
    RETURN NEW;
END $r5$;

CREATE FUNCTION gmi.apply_password_change(p_delivery uuid,p_digest bytea,
    p_issuer text,p_tenant text,p_connection text,p_target text,p_subject text,
    p_reset text,p_reset_value numeric,p_cutoff bigint,p_sent timestamptz,
    p_received timestamptz) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5$
DECLARE policy gmi.password_security_policy%ROWTYPE;
    prior gmi.password_change_receipts%ROWTYPE;
    owner_id uuid; account gmi.users%ROWTYPE;
    previous numeric; result text; stamp timestamptz;
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolcanlogin
        AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls))
        OR (SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname IN(session_user,'gmi_password_receiver_runtime'))<>1
        OR NOT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            JOIN pg_roles c ON c.oid=m.roleid WHERE r.rolname=session_user
            AND c.rolname='gmi_password_receiver_runtime' AND m.inherit_option
            AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Password notification principal rejected.'; END IF;
    PERFORM gmi.password_policy_lock();
    SELECT * INTO policy FROM gmi.password_security_policy WHERE singleton=1;
    IF NOT policy.active THEN RETURN jsonb_build_object('outcome','inactive'); END IF;
    IF p_issuer IS DISTINCT FROM policy.issuer
        OR p_tenant IS DISTINCT FROM policy.tenant
        OR p_connection IS DISTINCT FROM policy.connection_id
        OR p_target IS DISTINCT FROM policy.target_origin
        OR p_delivery IS NULL OR p_digest IS NULL OR octet_length(p_digest)<>32
        OR p_subject IS NULL OR octet_length(p_subject) NOT BETWEEN 1 AND 255
        OR p_sent IS NULL OR p_received IS NULL
        OR NOT isfinite(p_sent) OR NOT isfinite(p_received)
        OR (p_reset IS NOT NULL AND octet_length(p_reset)>40)
    THEN RAISE EXCEPTION 'Password notification rejected.'; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(p_delivery::text,18417));
    SELECT * INTO prior FROM gmi.password_change_receipts
        WHERE namespace='auth0-post-change-password-v1' AND delivery_id=p_delivery;
    IF FOUND THEN
        IF prior.digest<>p_digest THEN
            RETURN jsonb_build_object('outcome','conflict'); END IF;
        RETURN jsonb_build_object('outcome',prior.outcome,
            'decision_at',prior.decision_at);
    END IF;
    SELECT i.user_id INTO owner_id FROM gmi.external_identities i
        WHERE i.issuer=p_issuer AND i.subject=p_subject;
    stamp:=clock_timestamp();
    IF owner_id IS NULL THEN result:='unknown_identity';
    ELSE
        SELECT * INTO account FROM gmi.users WHERE user_id=owner_id FOR UPDATE;
        stamp:=clock_timestamp();
        IF account.status<>'active' OR account.deleted_at IS NOT NULL
        THEN result:='account_unavailable';
        ELSIF p_reset_value IS NULL OR p_cutoff IS NULL OR p_reset_value<0
            OR p_cutoff<>ceil(p_reset_value) OR p_cutoff>extract(epoch FROM stamp)+60
        THEN result:='unorderable';
        ELSE
            SELECT reset_value INTO previous FROM gmi.owner_password_security
                WHERE owner_user_id=owner_id;
            IF previous IS NOT NULL AND previous>=p_reset_value THEN result:='stale';
            ELSE
                INSERT INTO gmi.owner_password_security
                    VALUES(owner_id,p_reset_value,p_reset,p_cutoff,stamp)
                    ON CONFLICT(owner_user_id) DO UPDATE
                    SET reset_value=EXCLUDED.reset_value,
                        reset_text=EXCLUDED.reset_text,cutoff_second=EXCLUDED.cutoff_second,decision_at=EXCLUDED.decision_at;
                -- Cutoff is the revocation authority. Preserve legacy reasons and rows;
                -- every subsequent authorization checks it under this same user lock.
                result:='applied';
            END IF;
        END IF;
    END IF;
    INSERT INTO gmi.password_change_receipts VALUES('auth0-post-change-password-v1',
        p_delivery,p_digest,owner_id,
        CASE WHEN owner_id IS NULL THEN NULL ELSE p_reset END,
        p_sent,p_received,stamp,result);
    RETURN jsonb_build_object('outcome',result,'decision_at',stamp);
END $r5$;

CREATE FUNCTION gmi.inspect_password_change(p_delivery uuid,p_digest bytea)
RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $r5$
    SELECT jsonb_build_object('outcome',outcome,'decision_at',decision_at)
    FROM gmi.password_change_receipts WHERE namespace='auth0-post-change-password-v1'
        AND delivery_id=p_delivery AND digest=p_digest
$r5$;
"""


# Derive successor bodies only from immutable predecessor migration literals.
# No function reads deployment-selected SQL or uses PL/pgSQL EXECUTE.
def _predecessor(filename: str, name: str) -> str:
    import ast
    from pathlib import Path

    module = ast.parse(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    upgrade_node = next(
        n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "upgrade"
    )
    candidates = [
        n.value
        for n in ast.walk(upgrade_node)
        if isinstance(n, ast.Constant)
        and type(n.value) is str
        and "CREATE FUNCTION gmi." + name + "(" in n.value
    ]
    if not candidates:
        candidates = [
            n.value
            for n in ast.walk(module)
            if isinstance(n, ast.Constant)
            and type(n.value) is str
            and "CREATE FUNCTION gmi." + name + "(" in n.value
        ]
    if len(candidates) != 1:
        raise ValueError("Frozen predecessor function is ambiguous.")
    source = candidates[0]
    if filename == "g17aj0013_add_report_publication_permissions.py":
        bodies = [
            node.value.value
            for node in module.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "_LOCK_BODY"
                for target in node.targets
            )
            and isinstance(node.value, ast.Constant)
        ]
        if len(bodies) != 1:
            raise ValueError("Frozen report lock body unavailable.")
        source += bodies[0] + "$g17aj_lock$;"
    if filename == "r4ad0015_add_account_disablement.py":
        guards = [
            node.value.value
            for node in module.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "PRINCIPAL_GUARD"
                for target in node.targets
            )
            and isinstance(node.value, ast.Constant)
        ]
        if len(guards) != 1 or source.count("__PRINCIPAL_GUARD__") != 1:
            raise ValueError("Frozen principal guard unavailable.")
        source = source.replace("__PRINCIPAL_GUARD__", guards[0])
    start = source.index("CREATE FUNCTION gmi." + name + "(")
    source = source[start:]
    tag_start = source.index("AS $") + 3
    tag_end = source.index("$", tag_start + 1) + 1
    tag = source[tag_start:tag_end]
    end = source.index(tag + ";", tag_end) + len(tag) + 1
    return source[:end].replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)


def _begin(source: str, addition: str) -> str:
    before, separator, after = source.partition("BEGIN\n")
    if not separator:
        raise ValueError("Frozen function boundary unavailable.")
    return before + separator + addition + "\n" + after


def _amended_functions() -> tuple[str, ...]:
    statements: list[str] = []
    for filename, name in (
        (
            "g16l0006_add_verified_activation_and_first_session.py",
            "activate_verified_self_registered_account",
        ),
        (
            "g16p0008_add_stable_session_eviction.py",
            "sign_in_existing_binding_and_issue_application_session",
        ),
    ):
        source = _predecessor(filename, name)
        statements.append(
            _begin(
                source,
                """
    IF NOT gmi.password_issue_guard(p_authorization_attempt_id,p_session_id)
    THEN RAISE EXCEPTION 'Session authentication required.'; END IF;
""",
            )
        )
    for filename, names in (
        (
            "g16r0009_add_current_session_touch_and_revocation.py",
            ("touch_current_application_session", "revoke_current_application_session"),
        ),
        (
            "g16t0010_add_application_session_rotation.py",
            ("rotate_application_session",),
        ),
        (
            "g16v0011_add_own_session_inventory_and_revocation.py",
            (
                "revoke_one_other_own_application_session",
                "revoke_all_application_sessions",
            ),
        ),
    ):
        for name in names:
            source = _predecessor(filename, name)
            source = _begin(source, "    PERFORM gmi.password_policy_lock();")
            needle = "    IF account.user_id IS NULL"
            if source.count(needle) != 1:
                raise ValueError("Frozen session guard unavailable.")
            source = source.replace(
                needle,
                """    IF NOT gmi.password_session_guard(p_expected_user_id,
        p_current_session_id,p_current_session_token_hash,NULL)
       OR account.user_id IS NULL
""",
            )
            statements.append(source)
    cost = _predecessor(
        "g18m0014_add_durable_research_cost.py", "research_cost_command"
    )
    cost = _begin(cost, "    PERFORM gmi.password_policy_lock();")
    needle = "    IF p_action='reserve' THEN\n"
    if cost.count(needle) != 1:
        raise ValueError("Frozen cost boundary unavailable.")
    cost = cost.replace(
        needle,
        """
    IF p_action IN ('reserve','dispatch') AND gmi.password_policy_lock() THEN
        IF NOT gmi.password_business_guard(p_owner) THEN
            RETURN jsonb_build_object('outcome','authentication_required');
        END IF;
        IF p_action='dispatch' AND NOT EXISTS (
            SELECT 1 FROM gmi.password_cost_bindings b WHERE b.operation_id=p_operation
              AND b.owner_user_id=p_owner
              AND b.session_id=NULLIF(
                  current_setting('app.password_session_id',true),'')::uuid
              AND b.credential_digest=decode(NULLIF(
                  current_setting('app.password_credential_digest',true),''),'hex')
              AND b.deadline=NULLIF(
                  current_setting('app.password_deadline',true),'')::timestamptz
              AND b.policy_version='r5-fresh-auth-300-v1'
        ) THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    END IF;
    IF p_action='reserve' THEN
""",
    )
    needle = (
        "            VALUES(p_operation,p_owner,control.policy,"
        "first_reserve,second_reserve);"
    )
    if cost.count(needle) != 1:
        raise ValueError("Frozen cost insert unavailable.")
    cost = cost.replace(
        needle,
        needle
        + """
        IF gmi.password_policy_lock() THEN
            INSERT INTO gmi.password_cost_bindings VALUES(p_operation,p_owner,
                NULLIF(current_setting('app.password_session_id',true),'')::uuid,
                decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
                'r5-fresh-auth-300-v1',
                NULLIF(current_setting('app.password_deadline',true),'')::timestamptz);
        END IF;
""",
    )
    statements.append(cost)
    statements.append(
        _begin(
            _predecessor(
                "g17aj0013_add_report_publication_permissions.py",
                "lock_automatic_report_owner",
            ),
            "    PERFORM gmi.password_policy_lock();",
        )
    )
    return tuple(statements)


FUNCTION_SIGNATURES = {
    "password_policy_lock()": (
        "gmi_authenticated_runtime,gmi_auth_runtime,gmi_preauth_runtime,"
        "gmi_operator_runtime,gmi_auth_function_owner,gmi_operator_function_owner,"
        "gmi_password_receiver_runtime"
    ),
    "password_policy_state()": (
        "gmi_authenticated_runtime,gmi_auth_runtime,gmi_preauth_runtime,"
        "gmi_operator_runtime,gmi_password_receiver_runtime"
    ),
    "configure_password_security(text,text,text,text,boolean)": "gmi_operator_runtime",
    "mark_password_auth_attempt(uuid)": "gmi_auth_runtime",
    "prepare_password_authentication(uuid,bigint,bigint,uuid)": "gmi_auth_runtime",
    "password_issue_guard(uuid,uuid)": "gmi_auth_function_owner",
    "password_session_guard(uuid,uuid,bytea,timestamptz)": (
        "gmi_auth_function_owner,gmi_auth_runtime"
    ),
    "password_business_guard(uuid)": (
        "gmi_authenticated_runtime,gmi_auth_function_owner"
    ),
    "password_session_insert()": "gmi_schema_owner",
    "password_session_record()": "gmi_schema_owner",
    "password_session_update()": "gmi_schema_owner",
    "apply_password_change(uuid,bytea,text,text,text,text,text,text,"
    "numeric,bigint,timestamptz,timestamptz)": "gmi_password_receiver_runtime",
    "inspect_password_change(uuid,bytea)": "gmi_password_receiver_runtime",
}


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""
DO $r5_roles$
BEGIN
    IF current_user <> 'gmi_schema_owner'
       OR (SELECT count(*) FROM pg_roles WHERE rolname IN (
            'gmi_password_function_owner','gmi_password_receiver_runtime')
            AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
                OR rolreplication OR rolbypassrls)) <> 2
       OR EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname IN (
                'gmi_password_function_owner','gmi_password_receiver_runtime'))
       OR NOT pg_has_role('gmi_schema_owner','gmi_password_function_owner','SET')
    THEN RAISE EXCEPTION 'Password security role prerequisite rejected.'; END IF;
END $r5_roles$;
""")
    op.execute("GRANT USAGE,CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("GRANT USAGE ON SCHEMA gmi TO gmi_password_receiver_runtime")
    op.execute(DDL)
    # No receiver table access. Only the security-definer owner writes security
    # state; cost bindings belong exclusively to the existing cost function owner.
    privileges = {
        "password_security_policy": (
            "SELECT,UPDATE(active,issuer,tenant,connection_id,target_origin,activated_at)",
            ("SELECT", "UPDATE"),
        ),
        "owner_password_security": (
            "SELECT,INSERT,UPDATE(reset_value,reset_text,cutoff_second,decision_at)",
            ("SELECT", "INSERT", "UPDATE"),
        ),
        "password_change_receipts": ("SELECT,INSERT", ("SELECT", "INSERT")),
        "password_auth_attempts": (
            "SELECT,INSERT,UPDATE(auth_time,issued_at,session_id)",
            ("SELECT", "INSERT", "UPDATE"),
        ),
        "password_session_evidence": ("SELECT,INSERT", ("SELECT", "INSERT")),
    }
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        if table not in privileges:
            continue
        grant, commands = privileges[table]
        op.execute(f"GRANT {grant} ON gmi.{table} TO gmi_password_function_owner")
        for action in commands:
            clause = {
                "SELECT": "USING(true)",
                "INSERT": "WITH CHECK(true)",
                "UPDATE": "USING(true) WITH CHECK(true)",
            }[action]
            op.execute(
                f"CREATE POLICY password_{action.lower()} ON gmi.{table} "
                f"FOR {action} TO gmi_password_function_owner {clause}"
            )
    for table, columns, lock_column in (
        ("users", "user_id,role,status,created_at,updated_at,deleted_at", "user_id"),
        (
            "external_identities",
            "external_identity_id,user_id,issuer,subject,normalized_email,last_seen_at",
            None,
        ),
        (
            "application_sessions",
            "session_id,user_id,session_token_hash,created_at,last_seen_at,idle_expires_at,absolute_expires_at,revoked_at,revocation_reason,rotation_counter,safe_client_metadata",
            "session_id",
        ),
        (
            "oidc_authorization_attempts",
            "authorization_attempt_id,provider_issuer,created_at,consumed_at,completed_at,failed_at",
            "authorization_attempt_id",
        ),
    ):
        op.execute(
            f"GRANT SELECT({columns}) ON gmi.{table} TO gmi_password_function_owner"
        )
        op.execute(
            f"CREATE POLICY password_read ON gmi.{table} FOR SELECT "
            "TO gmi_password_function_owner USING(true)"
        )
        if lock_column:
            op.execute(
                f"GRANT UPDATE({lock_column}) ON gmi.{table} "
                "TO gmi_password_function_owner"
            )
            op.execute(
                f"CREATE POLICY password_lock ON gmi.{table} FOR UPDATE "
                "TO gmi_password_function_owner USING(true) WITH CHECK(true)"
            )
    op.execute(
        "GRANT SELECT,INSERT ON gmi.password_cost_bindings TO gmi_auth_function_owner"
    )
    op.execute(
        "CREATE POLICY password_cost_owner ON gmi.password_cost_bindings "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    op.execute(FUNCTIONS)
    for signature, roles in FUNCTION_SIGNATURES.items():
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {roles}")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    for name, timing, event in (
        ("insert", "BEFORE", "INSERT"),
        ("record", "AFTER", "INSERT"),
        ("update", "BEFORE", "UPDATE"),
    ):
        op.execute(
            f"CREATE TRIGGER password_session_{name} {timing} {event} "
            "ON gmi.application_sessions FOR EACH ROW "
            f"EXECUTE FUNCTION gmi.password_session_{name}()"
        )
    for table, owner_column in (
        ("automatic_reports", "owner_user_id"),
        ("automatic_report_artifacts", "owner_user_id"),
        ("users", "user_id"),
        ("external_identities", "user_id"),
        ("application_sessions", "user_id"),
    ):
        op.execute(
            f"CREATE POLICY password_business_access ON gmi.{table} AS RESTRICTIVE "
            "TO gmi_authenticated_runtime "
            f"USING(gmi.password_business_guard({owner_column})) "
            f"WITH CHECK(gmi.password_business_guard({owner_column}))"
        )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in _amended_functions():
        op.execute(statement)
    op.execute("SET LOCAL ROLE gmi_operator_function_owner")
    op.execute(
        _begin(
            _predecessor("r4ad0015_add_account_disablement.py", "disable_account"),
            "    PERFORM gmi.password_policy_lock();",
        )
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    # Intentional forward-only security state. No erased receipt, revived cookie
    # or silently weakened policy, even if an operator currently disables Web.
    raise RuntimeError(
        "Password-session security requires a reviewed forward migration."
    )
