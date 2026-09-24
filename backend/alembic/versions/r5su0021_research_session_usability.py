"""R5 research sessions and purpose-bound revocation; adoption stays explicit.

Revision r5su0021; sole predecessor r4jg0020. No policy transition at upgrade.
"""

import runpy
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "r5su0021"
down_revision: str | Sequence[str] | None = "r4jg0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

V1 = "r5-fresh-auth-300-v1"
V2 = "r5-research-idle1800-absolute14400-v2"

DDL = """
ALTER TABLE gmi.password_security_policy
    DROP CONSTRAINT password_security_policy_version_check;
ALTER TABLE gmi.password_security_policy
    ADD CONSTRAINT password_security_policy_version_check
    CHECK(version IN ('r5-fresh-auth-300-v1','r5-research-idle1800-absolute14400-v2'));
ALTER TABLE gmi.password_session_evidence
    DROP CONSTRAINT password_session_evidence_policy_version_check;
ALTER TABLE gmi.password_session_evidence
    DROP CONSTRAINT password_session_evidence_check1;
ALTER TABLE gmi.password_session_evidence
    ADD CONSTRAINT password_session_evidence_policy_version_check
    CHECK(policy_version IN (
        'r5-fresh-auth-300-v1','r5-research-idle1800-absolute14400-v2'));
ALTER TABLE gmi.password_session_evidence
    ADD CONSTRAINT password_session_evidence_deadline_check
    CHECK(isfinite(deadline) AND deadline<=to_timestamp(auth_time)+
        CASE policy_version WHEN 'r5-fresh-auth-300-v1' THEN interval '300 seconds'
        ELSE interval '14400 seconds' END);
ALTER TABLE gmi.password_cost_bindings
    DROP CONSTRAINT password_cost_bindings_policy_version_check;
ALTER TABLE gmi.password_cost_bindings
    ADD CONSTRAINT password_cost_bindings_policy_version_check
    CHECK(policy_version IN (
        'r5-fresh-auth-300-v1','r5-research-idle1800-absolute14400-v2'));
CREATE TABLE gmi.session_policy_transition (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    request_id uuid NOT NULL UNIQUE,
    prior_version text NOT NULL CHECK(prior_version='r5-fresh-auth-300-v1'),
    next_version text NOT NULL
        CHECK(next_version='r5-research-idle1800-absolute14400-v2'),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at))
);
CREATE TABLE gmi.session_revocation_intents (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id),
    intent_id uuid NOT NULL UNIQUE,
    session_id uuid NOT NULL REFERENCES gmi.application_sessions(session_id),
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    issuer text NOT NULL CHECK(octet_length(issuer) BETWEEN 1 AND 2048),
    subject text NOT NULL CHECK(octet_length(subject) BETWEEN 1 AND 512),
    purpose text NOT NULL CHECK(purpose IN ('revoke_other','revoke_all')),
    target_session_id uuid REFERENCES gmi.application_sessions(session_id),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    expires_at timestamptz NOT NULL CHECK(isfinite(expires_at)
        AND expires_at>created_at AND expires_at<=created_at+interval '10 minutes'),
    authorization_attempt_id uuid UNIQUE,
    state text NOT NULL CHECK(state IN ('pending','consumed','cancelled')),
    consumed_xid xid8,
    CHECK((state='consumed')=(consumed_xid IS NOT NULL)),
    CHECK((purpose='revoke_other' AND target_session_id IS NOT NULL)
        OR (purpose='revoke_all' AND target_session_id IS NULL))
);
"""

SESSION = """
CREATE FUNCTION gmi.research_session_basis(p_owner uuid,p_session uuid,p_digest bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_basis$
DECLARE result jsonb;
BEGIN
    IF NOT gmi.password_session_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN NULL; END IF;
    SELECT jsonb_build_object('created_at',s.created_at,
        'idle_expires_at',s.idle_expires_at,
        'absolute_expires_at',s.absolute_expires_at,'policy_version',e.policy_version)
        INTO result FROM gmi.application_sessions s
        JOIN gmi.password_session_evidence e USING(session_id)
        WHERE s.session_id=p_session AND s.user_id=p_owner;
    RETURN result;
END $r5su_basis$;

CREATE FUNCTION gmi.research_session_state(p_owner uuid,p_session uuid,p_digest bytea,
    p_lock bigint,p_activity boolean,p_event uuid,p_correlation uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su$
DECLARE s gmi.application_sessions%ROWTYPE; e gmi.password_session_evidence%ROWTYPE;
    stamp timestamptz; changed boolean:=false;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    PERFORM pg_advisory_xact_lock(p_lock);
    IF p_activity IS NULL
        OR NOT gmi.password_session_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    SELECT * INTO s FROM gmi.application_sessions WHERE session_id=p_session;
    SELECT * INTO e FROM gmi.password_session_evidence WHERE session_id=p_session;
    stamp:=clock_timestamp();
    IF s.idle_expires_at<=stamp OR s.absolute_expires_at<=stamp
       OR s.last_seen_at>stamp OR s.created_at>stamp
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF e.policy_version='r5-research-idle1800-absolute14400-v2' THEN
        IF p_activity THEN
            UPDATE gmi.application_sessions
                SET idle_expires_at=least(greatest(idle_expires_at,
                    stamp+interval '1800 seconds'),absolute_expires_at),
                    last_seen_at=CASE WHEN last_seen_at+interval '5 minutes'<=stamp
                        THEN stamp ELSE last_seen_at END
                WHERE session_id=p_session RETURNING * INTO s;
            IF s.last_seen_at=stamp THEN
                INSERT INTO gmi.security_audit_events (
                    security_audit_event_id,occurred_at,event_name,outcome,
                    reason_code,authorization_attempt_id,provider_alias,intent,
                    correlation_id,subject_user_id,external_identity_id,
                    application_session_id
                ) VALUES (p_event,stamp,'session_touched','succeeded',
                    NULL,NULL,'auth0',NULL,p_correlation,p_owner,NULL,p_session);
            END IF;
            changed:=true;
        END IF;
    ELSE
        -- Preserve predecessor behavior exactly on predecessor session rows.
        PERFORM gmi.touch_current_application_session(
            p_owner,p_session,p_digest,p_lock,stamp,p_event,p_correlation);
        SELECT * INTO s FROM gmi.application_sessions WHERE session_id=p_session;
        changed:=s.last_seen_at=stamp;
    END IF;
    RETURN jsonb_build_object('outcome','available','user_id',s.user_id,
        'session_id',s.session_id,'last_seen_at',s.last_seen_at,
        'idle_expires_at',s.idle_expires_at,'timestamps_updated',changed,
        'policy_version',coalesce(e.policy_version,'r5-fresh-auth-300-v1'),
        'database_checked_at',stamp);
END $r5su$;
"""

TRANSITION = """
CREATE FUNCTION gmi.transition_research_session_policy(
    p_request uuid,p_expected text,p_target text,
    p_issuer text,p_tenant text,p_connection text,p_origin text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_transition$
DECLARE prior gmi.session_policy_transition%ROWTYPE;
BEGIN
__OPERATOR_GUARD__
    IF p_request IS NULL OR p_expected IS DISTINCT FROM 'r5-fresh-auth-300-v1'
       OR p_target IS DISTINCT FROM 'r5-research-idle1800-absolute14400-v2'
    THEN RAISE EXCEPTION 'Session policy transition rejected.'; END IF;
    PERFORM pg_advisory_xact_lock(18417,1);
    IF gmi.research_cost_revision()<>'r5su0021' OR NOT EXISTS(
        SELECT 1 FROM gmi.password_security_policy WHERE singleton=1 AND active
            AND issuer=p_issuer AND tenant=p_tenant AND connection_id=p_connection
            AND target_origin=p_origin)
    THEN RAISE EXCEPTION 'Session policy configuration mismatch.'; END IF;
    SELECT * INTO prior FROM gmi.session_policy_transition WHERE singleton=1;
    IF FOUND THEN
        IF prior.request_id<>p_request OR NOT EXISTS(
            SELECT 1 FROM gmi.password_security_policy
                WHERE singleton=1 AND active AND version=p_target)
        THEN RAISE EXCEPTION 'Session policy transition conflict.'; END IF;
        RETURN jsonb_build_object('outcome','transitioned','request_id',p_request);
    END IF;
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT EXISTS(SELECT 1 FROM gmi.password_security_policy
            WHERE singleton=1 AND active AND version=p_expected)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE enabled OR held_units<>0 OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE held_units<>0 OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_operations
            WHERE NOT closed OR NOT slot_released
            OR extraction_state IN ('reserved','dispatched')
            OR synthesis_state IN ('reserved','dispatched'))
    THEN RAISE EXCEPTION 'Session policy transition requires drained closed research.';
    END IF;
    UPDATE gmi.password_security_policy SET version=p_target WHERE singleton=1;
    INSERT INTO gmi.session_policy_transition
        VALUES(1,p_request,p_expected,p_target,clock_timestamp());
    RETURN jsonb_build_object('outcome','transitioned','request_id',p_request);
END $r5su_transition$;

CREATE FUNCTION gmi.inspect_research_session_policy() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_inspect$
    SELECT jsonb_build_object('version',p.version,'active',p.active,
        'request_id',t.request_id,'occurred_at',t.occurred_at)
    FROM gmi.password_security_policy p
    LEFT JOIN gmi.session_policy_transition t ON p.singleton=t.singleton
    WHERE p.singleton=1
$r5su_inspect$;
"""

INTENTS = """
CREATE FUNCTION gmi.session_revocation_intent(
    p_action text,p_owner uuid,p_session uuid,p_digest bytea,p_intent uuid,
    p_purpose text,p_target uuid,p_attempt uuid,p_lock bigint) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_intent$
DECLARE item gmi.session_revocation_intents%ROWTYPE;
    identity gmi.external_identities%ROWTYPE;
    stamp timestamptz; recent boolean;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF NOT EXISTS(SELECT 1 FROM gmi.password_security_policy
        WHERE singleton=1 AND active
            AND version='r5-research-idle1800-absolute14400-v2')
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    PERFORM pg_advisory_xact_lock(p_lock);
    IF NOT gmi.password_session_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    stamp:=clock_timestamp();
    SELECT * INTO identity FROM gmi.external_identities
        WHERE user_id=p_owner AND issuer=(SELECT issuer
            FROM gmi.password_security_policy WHERE singleton=1);
    IF identity.external_identity_id IS NULL
    THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
    SELECT * INTO item FROM gmi.session_revocation_intents
        WHERE owner_user_id=p_owner FOR UPDATE;
    stamp:=clock_timestamp();
    IF NOT gmi.password_session_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    IF p_action='create' THEN
        IF p_intent IS NULL OR p_attempt IS NOT NULL
            OR p_purpose IS NULL OR p_purpose NOT IN ('revoke_other','revoke_all')
            OR (p_purpose='revoke_all' AND p_target IS NOT NULL)
            OR (p_purpose='revoke_other' AND
                (p_target IS NULL OR p_target=p_session OR NOT EXISTS(
                    SELECT 1 FROM gmi.application_sessions WHERE session_id=p_target
                        AND user_id=p_owner AND revoked_at IS NULL
                        AND idle_expires_at>stamp AND absolute_expires_at>stamp)))
        THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
        INSERT INTO gmi.session_revocation_intents AS stored
            (owner_user_id,intent_id,session_id,credential_digest,issuer,subject,
             purpose,target_session_id,created_at,expires_at,authorization_attempt_id,
             state,consumed_xid)
            VALUES(p_owner,p_intent,p_session,p_digest,identity.issuer,identity.subject,
                p_purpose,p_target,stamp,stamp+interval '10 minutes',
                NULL,'pending',NULL)
            ON CONFLICT(owner_user_id) DO UPDATE SET
                intent_id=EXCLUDED.intent_id,session_id=EXCLUDED.session_id,
                credential_digest=EXCLUDED.credential_digest,issuer=EXCLUDED.issuer,
                subject=EXCLUDED.subject,purpose=EXCLUDED.purpose,
                target_session_id=EXCLUDED.target_session_id,
                created_at=EXCLUDED.created_at,
                expires_at=EXCLUDED.expires_at,authorization_attempt_id=NULL,
                state='pending',consumed_xid=NULL
            RETURNING stored.* INTO item;
    ELSE
        IF item.owner_user_id IS NULL OR item.state<>'pending'
            OR item.session_id<>p_session OR item.credential_digest<>p_digest
            OR item.issuer<>identity.issuer OR item.subject<>identity.subject
            OR item.expires_at<=stamp
        THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
        IF p_action='read' THEN
            IF p_intent IS NOT NULL OR p_purpose IS NOT NULL OR p_target IS NOT NULL
                OR p_attempt IS NOT NULL
            THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
        ELSE
            IF p_intent IS DISTINCT FROM item.intent_id
                OR p_purpose IS DISTINCT FROM item.purpose
                OR p_target IS DISTINCT FROM item.target_session_id
            THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
            IF p_action='cancel' AND p_attempt IS NULL THEN
                UPDATE gmi.session_revocation_intents SET state='cancelled'
                    WHERE owner_user_id=p_owner;
                RETURN jsonb_build_object('outcome','cancelled');
            ELSIF p_action='link' AND item.authorization_attempt_id IS NULL
                AND p_attempt IS NOT NULL AND EXISTS(
                    SELECT 1 FROM gmi.oidc_authorization_attempts a
                    JOIN gmi.password_auth_attempts b USING(authorization_attempt_id)
                    WHERE a.authorization_attempt_id=p_attempt
                        AND a.intent='sign_in' AND a.provider_issuer=item.issuer
                        AND a.expires_at>stamp AND a.consumed_at IS NULL
                        AND a.failed_at IS NULL AND b.fresh_requested)
            THEN
                UPDATE gmi.session_revocation_intents
                    SET authorization_attempt_id=p_attempt WHERE owner_user_id=p_owner;
            ELSIF p_action<>'consume' OR p_attempt IS NOT NULL THEN
                RETURN jsonb_build_object('outcome','forbidden');
            END IF;
        END IF;
    END IF;
    SELECT stamp>=to_timestamp(e.auth_time)
        AND stamp<to_timestamp(e.auth_time)+interval '300 seconds'
        INTO recent FROM gmi.password_session_evidence e WHERE e.session_id=p_session;
    IF p_action='consume' THEN
        IF recent IS NOT TRUE
        THEN RETURN jsonb_build_object('outcome','reauthentication_required'); END IF;
        UPDATE gmi.session_revocation_intents
            SET state='consumed',consumed_xid=pg_current_xact_id()
            WHERE owner_user_id=p_owner;
        RETURN jsonb_build_object('outcome','consumed');
    END IF;
    RETURN jsonb_build_object('outcome','pending','intent_id',item.intent_id,
        'purpose',item.purpose,'target_session_id',item.target_session_id,
        'expires_at',item.expires_at,'recent_authentication',coalesce(recent,false));
END $r5su_intent$;

CREATE FUNCTION gmi.rebind_session_revocation_intent(
    p_attempt uuid,p_owner uuid,p_session uuid,p_digest bytea,p_identity uuid)
RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_rebind$
DECLARE item gmi.session_revocation_intents%ROWTYPE; stamp timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    SELECT * INTO item FROM gmi.session_revocation_intents
        WHERE authorization_attempt_id=p_attempt;
    IF NOT FOUND THEN RETURN true; END IF;
    -- Issuance already owns the identity, owner and session-set locks.
    IF item.owner_user_id<>p_owner OR item.session_id=p_session
        OR item.state<>'pending'
        OR NOT EXISTS(SELECT 1 FROM gmi.external_identities i
            JOIN gmi.oidc_authorization_attempts a ON a.provider_issuer=i.issuer
            WHERE a.authorization_attempt_id=p_attempt AND a.intent='sign_in'
                AND i.external_identity_id=p_identity AND i.user_id=p_owner
                AND i.issuer=item.issuer AND i.subject=item.subject)
    THEN RETURN false; END IF;
    IF NOT gmi.password_session_guard(
            p_owner,item.session_id,item.credential_digest,NULL)
        OR NOT gmi.password_session_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN false; END IF;
    stamp:=clock_timestamp();
    IF item.expires_at<=stamp OR NOT EXISTS(
        SELECT 1 FROM gmi.password_session_evidence e
        WHERE e.session_id=p_session AND e.authorization_attempt_id=p_attempt
            AND stamp>=to_timestamp(e.auth_time)
            AND stamp<to_timestamp(e.auth_time)+interval '300 seconds')
    THEN RETURN false; END IF;
    UPDATE gmi.session_revocation_intents
        SET session_id=p_session,credential_digest=p_digest
        WHERE owner_user_id=p_owner AND intent_id=item.intent_id AND state='pending';
    RETURN FOUND;
END $r5su_rebind$;

CREATE FUNCTION gmi.require_session_revocation_intent(
    p_owner uuid,p_session uuid,p_digest bytea,p_purpose text,p_target uuid)
RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $r5su_require$
BEGIN
    PERFORM gmi.password_policy_lock();
    IF NOT EXISTS(SELECT 1 FROM gmi.password_security_policy
        WHERE singleton=1 AND version='r5-research-idle1800-absolute14400-v2')
    THEN RETURN true; END IF;
    RETURN EXISTS(SELECT 1 FROM gmi.session_revocation_intents i
        JOIN gmi.password_session_evidence e ON e.session_id=i.session_id
        WHERE i.owner_user_id=p_owner AND i.session_id=p_session
            AND i.credential_digest=p_digest AND i.purpose=p_purpose
            AND i.target_session_id IS NOT DISTINCT FROM p_target
            AND i.state='consumed' AND i.consumed_xid=pg_current_xact_id()
            AND i.expires_at>clock_timestamp()
            AND to_timestamp(e.auth_time)<=clock_timestamp()
            AND to_timestamp(e.auth_time)+interval '300 seconds'>clock_timestamp());
END $r5su_require$;
"""


def _replace(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Frozen R5 predecessor is ambiguous.")
    return source.replace(old, new, 1)


def _function(source: str, name: str) -> str:
    start = source.index("CREATE FUNCTION gmi." + name + "(")
    end = source.index("END $r5$;", start) + len("END $r5$;")
    return source[start:end].replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)


def _security_functions(previous: str) -> tuple[str, ...]:
    guard = _function(previous, "password_session_guard")
    guard = _replace(
        guard,
        "AND evidence.policy_version='r5-fresh-auth-300-v1'",
        "AND evidence.policy_version IN ('r5-fresh-auth-300-v1',"
        "'r5-research-idle1800-absolute14400-v2')"
        " AND evidence.deadline=sess.absolute_expires_at",
    )
    business = _function(previous, "password_business_guard")
    business = _replace(
        business,
        "OR current_setting('app.password_policy_version',true)\n"
        "            IS DISTINCT FROM 'r5-fresh-auth-300-v1'",
        "OR NOT EXISTS(SELECT 1 FROM gmi.password_session_evidence e\n"
        "            WHERE e.session_id=NULLIF(\n"
        "                current_setting('app.password_session_id',true),'')::uuid\n"
        "            AND e.owner_user_id=p_owner AND e.policy_version=\n"
        "                current_setting('app.password_policy_version',true))",
    )
    insertion = _function(previous, "password_session_insert")
    insertion = _replace(
        insertion,
        "    NEW.absolute_expires_at:=least(NEW.absolute_expires_at,",
        """    IF (SELECT version FROM gmi.password_security_policy WHERE singleton=1)
            ='r5-research-idle1800-absolute14400-v2' THEN
        IF current_setting('app.research_session_policy',true)
            IS DISTINCT FROM 'r5-research-idle1800-absolute14400-v2'
        THEN RAISE EXCEPTION 'Session issuance policy mismatch.'; END IF;
        NEW.created_at:=stamp;
        NEW.last_seen_at:=stamp;
        NEW.absolute_expires_at:=least(stamp+interval '14400 seconds',
            to_timestamp(basis.auth_time)+interval '14400 seconds');
        NEW.idle_expires_at:=least(stamp+interval '1800 seconds',
            NEW.absolute_expires_at);
        RETURN NEW;
    END IF;
    NEW.absolute_expires_at:=least(NEW.absolute_expires_at,""",
    )
    record = _function(previous, "password_session_record")
    record = _replace(
        record,
        "a.issued_at,'r5-fresh-auth-300-v1',NEW.absolute_expires_at",
        "a.issued_at,(SELECT version FROM gmi.password_security_policy "
        "WHERE singleton=1),NEW.absolute_expires_at",
    )
    update = _function(previous, "password_session_update")
    update = _replace(
        update,
        "    RETURN NEW;\nEND $r5$;",
        """    IF EXISTS(SELECT 1 FROM gmi.password_session_evidence e
        WHERE e.session_id=OLD.session_id
        AND e.policy_version='r5-research-idle1800-absolute14400-v2') THEN
        IF NEW.revoked_at IS NULL AND (
            OLD.idle_expires_at<=clock_timestamp()
            OR NEW.idle_expires_at<OLD.idle_expires_at
            OR NEW.idle_expires_at>least(clock_timestamp()+interval '1800 seconds',
                OLD.absolute_expires_at)
            OR NEW.last_seen_at>clock_timestamp()) THEN
            RAISE EXCEPTION 'Session authentication required.';
        END IF;
    END IF;
    RETURN NEW;
END $r5$;""",
    )
    return guard, business, insertion, record, update


def upgrade() -> None:
    base = runpy.run_path(
        str(Path(__file__).with_name("r5ps0017_password_session_safety.py"))
    )
    cost = runpy.run_path(
        str(Path(__file__).with_name("r1lm0018_gpt6_luna_policy_transition.py"))
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    for table in ("session_policy_transition", "session_revocation_intents"):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        privileges = (
            "SELECT,INSERT"
            if table == "session_policy_transition"
            else "SELECT,INSERT,UPDATE"
        )
        op.execute(f"GRANT {privileges} ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    op.execute(
        "GRANT UPDATE(version) ON gmi.password_security_policy "
        "TO gmi_auth_function_owner"
    )
    op.execute(
        "GRANT SELECT ON gmi.password_security_policy,gmi.password_session_evidence "
        "TO gmi_auth_function_owner"
    )
    op.execute(
        "GRANT SELECT(authorization_attempt_id,fresh_requested) "
        "ON gmi.password_auth_attempts TO gmi_auth_function_owner"
    )
    for table in (
        "password_security_policy",
        "password_session_evidence",
        "password_auth_attempts",
    ):
        op.execute(
            f"CREATE POLICY usability_read ON gmi.{table} FOR SELECT "
            "TO gmi_auth_function_owner USING(true)"
        )
    op.execute(
        "CREATE POLICY usability_transition ON gmi.password_security_policy "
        "FOR UPDATE TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    # PostgreSQL requires schema CREATE even when replacing an owned function.
    for statement in _security_functions(base["FUNCTIONS"]):
        op.execute(statement)
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(SESSION)
    op.execute(INTENTS)
    op.execute(TRANSITION.replace("__OPERATOR_GUARD__", cost["OPERATOR_GUARD"]))
    for signature, role in (
        (
            "session_revocation_intent(text,uuid,uuid,bytea,uuid,text,uuid,uuid,bigint)",
            "gmi_auth_runtime",
        ),
        (
            "rebind_session_revocation_intent(uuid,uuid,uuid,bytea,uuid)",
            "gmi_auth_runtime",
        ),
        (
            "require_session_revocation_intent(uuid,uuid,bytea,text,uuid)",
            "gmi_auth_function_owner",
        ),
        ("research_session_basis(uuid,uuid,bytea)", "gmi_auth_runtime"),
        (
            "research_session_state(uuid,uuid,bytea,bigint,boolean,uuid,uuid)",
            "gmi_auth_runtime",
        ),
        (
            "transition_research_session_policy(uuid,text,text,text,text,text,text)",
            "gmi_operator_runtime",
        ),
        (
            "inspect_research_session_policy()",
            "gmi_operator_runtime,gmi_auth_runtime,"
            "gmi_preauth_runtime,gmi_authenticated_runtime",
        ),
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role}")
    # Preserve the original cost ledger and settle/close paths; bind each new
    # reserve to its own stored session policy, and compare that version at dispatch.
    amended = base["_amended_functions"]()
    for name, purpose, target in (
        (
            "revoke_one_other_own_application_session",
            "revoke_other",
            "p_target_session_id",
        ),
        ("revoke_all_application_sessions", "revoke_all", "NULL"),
    ):
        statement = next(s for s in amended if "FUNCTION gmi." + name + "(" in s)
        statement = _replace(
            statement,
            "    IF NOT gmi.password_session_guard(p_expected_user_id,",
            "    IF NOT gmi.require_session_revocation_intent(p_expected_user_id,\n"
            "        p_current_session_id,p_current_session_token_hash,'"
            + purpose
            + "',"
            + target
            + ")\n"
            "       OR NOT gmi.password_session_guard(p_expected_user_id,",
        )
        op.execute(statement)
    rotation = next(
        s for s in amended if "FUNCTION gmi.rotate_application_session(" in s
    )
    rotation = _replace(
        rotation,
        "idle_expires_at = LEAST(\n"
        "                   p_observed_at + INTERVAL '12 hours',\n"
        "                   session_row.absolute_expires_at\n"
        "               ),",
        "idle_expires_at = CASE WHEN EXISTS(SELECT 1 "
        "FROM gmi.password_session_evidence e\n"
        "                   WHERE e.session_id=p_current_session_id "
        "AND e.policy_version='"
        + V2
        + "') THEN session_row.idle_expires_at ELSE LEAST(\n"
        "                   p_observed_at + INTERVAL '12 hours',\n"
        "                   session_row.absolute_expires_at) END,",
    )
    rotation = _replace(
        rotation,
        "    IF NOT gmi.password_session_guard(p_expected_user_id,",
        "    IF EXISTS(SELECT 1 FROM gmi.password_session_evidence e\n"
        "        WHERE e.session_id=p_current_session_id AND e.policy_version='"
        + V2
        + "') THEN\n"
        "        p_observed_at:=clock_timestamp();\n"
        "    END IF;\n"
        "    IF NOT gmi.password_session_guard(p_expected_user_id,",
    )
    op.execute(rotation)
    # A predecessor runtime may still resolve via the old touch signature.
    # Such a passive check must never become v2 activity.
    touch = next(
        s for s in amended if "FUNCTION gmi.touch_current_application_session(" in s
    )
    touch = _replace(
        touch,
        "    IF p_observed_at\n"
        "            < current_session.last_seen_at + INTERVAL '5 minutes' THEN",
        "    IF EXISTS(SELECT 1 FROM gmi.password_session_evidence e\n"
        "            WHERE e.session_id=p_current_session_id AND e.policy_version='"
        + V2
        + "') OR p_observed_at\n"
        "            < current_session.last_seen_at + INTERVAL '5 minutes' THEN",
    )
    op.execute(touch)
    command = next(s for s in amended if "FUNCTION gmi.research_cost_command(" in s)
    command = _replace(
        command,
        "AND b.policy_version='r5-fresh-auth-300-v1'",
        "AND b.policy_version=current_setting('app.password_policy_version',true)",
    )
    command = _replace(
        command,
        "                'r5-fresh-auth-300-v1',",
        "                current_setting('app.password_policy_version',true),",
    )
    op.execute(command)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    raise RuntimeError("Session usability requires closed forward repair.")
