"""Typed absence and trusted first binding; adoption remains explicit."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = "r5na0027"
down_revision: str | Sequence[str] | None = "r5ri0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DDL = """
ALTER TABLE gmi.password_revalidation_policy
    ADD COLUMN absence_request_id uuid UNIQUE,
    ADD COLUMN absence_adopted_at timestamptz,
    ADD CONSTRAINT absence_adoption CHECK(
        (absence_request_id IS NULL AND absence_adopted_at IS NULL)
        OR (absence_request_id IS NOT NULL AND absence_adopted_at IS NOT NULL
            AND isfinite(absence_adopted_at) AND required AND coverage='application'));
ALTER TABLE gmi.password_revalidation_observations
    ALTER COLUMN reset_value DROP NOT NULL,
    ADD COLUMN observation_kind text NOT NULL DEFAULT 'present',
    ADD CONSTRAINT observation_shape CHECK(
        (observation_kind='present' AND reset_value IS NOT NULL AND reset_value>=0)
        OR (observation_kind='absent' AND reset_value IS NULL));
ALTER TABLE gmi.password_revalidation_requests
    ADD COLUMN observation_kind text,
    ADD CONSTRAINT request_observation_shape CHECK(
        observation_kind IS NULL
        OR (observation_kind='present' AND reset_value IS NOT NULL AND reset_value>=0)
        OR (observation_kind='absent' AND reset_value IS NULL));
CREATE TABLE gmi.password_first_bindings (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id),
    external_identity_id uuid NOT NULL UNIQUE
        REFERENCES gmi.external_identities(external_identity_id),
    authorization_attempt_id uuid NOT NULL UNIQUE,
    replay_digest bytea NOT NULL CHECK(octet_length(replay_digest)=32),
    session_id uuid NOT NULL,
    bound_at timestamptz NOT NULL CHECK(isfinite(bound_at)),
    identity_key bytea NOT NULL CHECK(octet_length(identity_key)=32)
);
CREATE TABLE gmi.password_change_signals (
    identity_key bytea PRIMARY KEY CHECK(octet_length(identity_key)=32),
    first_seen_at timestamptz NOT NULL CHECK(isfinite(first_seen_at))
);
CREATE INDEX ix_revalidation_known_time
    ON gmi.password_revalidation_requests(external_identity_id)
    WHERE reset_value IS NOT NULL;
"""

ELIGIBLE = """
CREATE FUNCTION gmi.password_absence_eligible(p_owner uuid,p_identity uuid)
RETURNS boolean LANGUAGE sql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $na$
    SELECT EXISTS(
        SELECT 1 FROM gmi.password_first_bindings b
        JOIN gmi.external_identities i USING(external_identity_id)
        JOIN gmi.users u ON u.user_id=i.user_id
        JOIN gmi.password_revalidation_policy p ON p.singleton=1
        JOIN gmi.password_security_policy s ON s.singleton=1 AND s.issuer=i.issuer
        WHERE b.owner_user_id=p_owner AND i.user_id=p_owner
            AND i.external_identity_id=p_identity AND i.email_verified
            AND b.identity_key=sha256(convert_to(i.issuer||chr(10)||i.subject,'UTF8'))
            AND u.status='active' AND u.deleted_at IS NULL
            AND p.required AND p.absence_request_id IS NOT NULL
            AND b.bound_at>=p.absence_adopted_at
            AND (SELECT count(*) FROM gmi.external_identities WHERE user_id=p_owner)=1
            AND NOT EXISTS(SELECT 1 FROM gmi.owner_password_security
                WHERE owner_user_id=p_owner)
            AND NOT EXISTS(SELECT 1 FROM gmi.password_change_receipts
                WHERE owner_user_id=p_owner)
            AND NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
                WHERE external_identity_id=p_identity AND reset_value IS NOT NULL)
            AND NOT EXISTS(SELECT 1 FROM gmi.password_change_signals
                WHERE identity_key=sha256(convert_to(
                    i.issuer||chr(10)||i.subject,'UTF8')))
    )
$na$;
"""

ADOPT = """
CREATE FUNCTION gmi.adopt_password_absence(p_request uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $na$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolcanlogin
        AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls))
        OR (SELECT count(*) FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles
            WHERE rolname=session_user))<>1
        OR NOT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.roleid
            WHERE m.member=(SELECT oid FROM pg_roles WHERE rolname=session_user)
            AND r.rolname='gmi_operator_runtime' AND m.inherit_option
            AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Absence adoption principal rejected.'; END IF;
    PERFORM pg_advisory_xact_lock(18417,1);
    PERFORM pg_advisory_xact_lock(18417,22);
    IF p_request IS NULL OR gmi.research_cost_revision()<>'r5na0027'
        OR NOT EXISTS(SELECT 1 FROM gmi.password_security_policy WHERE singleton=1
            AND active AND version='r5-research-idle1800-absolute14400-v2')
        OR NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_policy WHERE singleton=1
            AND required AND coverage='application' AND daily_users=3000
            AND daily_tokens=24 AND max_inflight=8)
    THEN RAISE EXCEPTION 'Absence adoption prerequisites rejected.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_policy
        WHERE absence_request_id IS NOT NULL)
    THEN
        RETURN EXISTS(SELECT 1 FROM gmi.password_revalidation_policy
            WHERE absence_request_id=p_request);
    END IF;
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE enabled OR held_units<>0 OR active_count<>0)
        OR EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE held_units<>0 OR active_count<>0)
        OR EXISTS(SELECT 1 FROM gmi.research_cost_operations
            WHERE NOT closed OR NOT slot_released
                OR extraction_state IN ('reserved','dispatched')
                OR synthesis_state IN ('reserved','dispatched'))
        OR (gmi.password_revalidation_state()->>'inflight')::integer<>0
    THEN RAISE EXCEPTION 'Absence adoption requires closed drained research.'; END IF;
    UPDATE gmi.password_revalidation_policy SET absence_request_id=p_request,
        absence_adopted_at=clock_timestamp() WHERE singleton=1;
    RETURN true;
END $na$;
"""


def amend(signature: str, changes: tuple[tuple[str, str], ...]) -> None:
    """Amend the installed head, preserving every subsequent migration overlay."""
    body = (
        op.get_bind()
        .execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
            {"signature": "gmi." + signature},
        )
        .scalar_one()
    )
    if not isinstance(body, str):
        raise ValueError("Absence predecessor unavailable.")
    for old, new in changes:
        if body.count(old) != 1:
            raise ValueError("Absence predecessor is ambiguous.")
        body = body.replace(old, new, 1)
    op.execute(body)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    op.execute(
        "GRANT SELECT(email_verified) ON gmi.external_identities "
        "TO gmi_password_function_owner"
    )
    for table in ("password_first_bindings", "password_change_signals"):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_password_function_owner")
        op.execute(
            f"CREATE POLICY absence_security ON gmi.{table} "
            "TO gmi_password_function_owner USING(true) WITH CHECK(true)"
        )
    op.execute(
        "GRANT SELECT,INSERT ON gmi.password_first_bindings TO gmi_auth_function_owner"
    )
    op.execute(
        "CREATE POLICY absence_binding ON gmi.password_first_bindings "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("GRANT SELECT ON gmi.password_change_signals TO gmi_auth_function_owner")
    op.execute(
        "CREATE POLICY absence_signal_read ON gmi.password_change_signals "
        "FOR SELECT TO gmi_auth_function_owner USING(true)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    op.execute(ELIGIBLE)
    op.execute(
        "REVOKE ALL ON FUNCTION gmi.password_absence_eligible(uuid,uuid) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.password_absence_eligible(uuid,uuid) "
        "TO gmi_auth_function_owner"
    )
    _observations()
    _signals()
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(ADOPT)
    op.execute("REVOKE ALL ON FUNCTION gmi.adopt_password_absence(uuid) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.adopt_password_absence(uuid) "
        "TO gmi_operator_runtime"
    )
    _binding()
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def _observations() -> None:
    amend(
        "password_revalidation_state()",
        (
            (
                "'daily_tokens',daily_tokens,'request_id',request_id,",
                "'daily_tokens',daily_tokens,'request_id',request_id,"
                "'absence_request_id',absence_request_id,'absence_adopted_at',absence_adopted_at,",
            ),
        ),
    )
    # The same owner lock serializes Action, completion, confirmation and business use.
    amend(
        "password_revalidation_guard(uuid)",
        (
            (
                "    stamp:=clock_timestamp();",
                "    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;\n"
                "    stamp:=clock_timestamp();",
            ),
            (
                "            AND r.valid_until=o.valid_until)",
                "            AND r.valid_until=o.valid_until\n"
                "            AND (o.observation_kind='present' OR "
                "gmi.password_absence_eligible(p_owner,i.external_identity_id)))",
            ),
        ),
    )
    amend(
        "claim_password_revalidation(uuid,uuid,text,uuid,bytea)",
        (
            (
                "            AND r.policy_request_id=p.request_id "
                "AND r.outcome='observed')",
                "            AND r.policy_request_id=p.request_id "
                "AND r.outcome='observed'\n"
                "            AND (o.observation_kind='present' OR "
                "gmi.password_absence_eligible(p_owner,i.external_identity_id)))",
            ),
            (
                "            AND r.outcome='observed';",
                "            AND r.outcome='observed' "
                "AND (o.observation_kind='present' OR "
                "gmi.password_absence_eligible(p_owner,i.external_identity_id));",
            ),
            (
                "        'valid_until',stamp+interval '600 seconds');",
                "        'valid_until',stamp+interval '600 seconds',\n"
                "        'absence_enabled',p.absence_request_id IS NOT NULL);",
            ),
        ),
    )
    amend(
        "complete_password_revalidation(uuid,text,numeric,bigint,timestamptz,bytea)",
        (
            (
                "    IF NOT p.required OR "
                "r.policy_request_id<>p.request_id OR NOT r.user_permitted",
                """    IF p_reset IS NULL AND p_value IS NULL AND p_cutoff IS NULL THEN
        IF NOT p.required OR p.absence_request_id IS NULL
            OR r.policy_request_id<>p.request_id OR NOT r.user_permitted
            OR r.deadline<=stamp OR r.valid_until<=stamp
            OR p_received IS NULL OR NOT isfinite(p_received)
            OR p_received<r.started_at OR p_received>stamp
            OR p_digest IS NULL OR octet_length(p_digest)<>32
            OR NOT gmi.password_absence_eligible(r.owner_user_id,r.external_identity_id)
        THEN RETURN false; END IF;
        IF r.outcome='observed' THEN
            RETURN r.observation_kind='absent' AND r.digest=p_digest
                AND r.received_at=p_received;
        END IF;
        IF r.outcome<>'unknown' THEN RETURN false; END IF;
        INSERT INTO gmi.password_revalidation_observations(
            external_identity_id,request_id,reset_value,valid_until,observation_kind)
            VALUES(r.external_identity_id,p_request,NULL,r.valid_until,'absent')
            ON CONFLICT(external_identity_id) DO UPDATE
            SET request_id=EXCLUDED.request_id,valid_until=EXCLUDED.valid_until,
                reset_value=NULL,observation_kind='absent'
            WHERE gmi.password_revalidation_observations.observation_kind='absent';
        IF NOT FOUND THEN RETURN false; END IF;
        UPDATE gmi.password_revalidation_requests SET outcome='observed',
            observation_kind='absent',decision_at=stamp,received_at=p_received,
            digest=p_digest WHERE request_id=p_request;
        RETURN true;
    END IF;
    IF NOT p.required OR r.policy_request_id<>p.request_id OR NOT r.user_permitted""",
            ),
            (
                "    INSERT INTO gmi.password_revalidation_observations\n"
                "        VALUES(r.external_identity_id,"
                "p_request,p_value,r.valid_until)",
                "    INSERT INTO gmi.password_revalidation_observations\n"
                "        VALUES(r.external_identity_id,"
                "p_request,p_value,r.valid_until,'present')",
            ),
            (
                "            reset_value=EXCLUDED.reset_value,"
                "valid_until=EXCLUDED.valid_until;",
                "            reset_value=EXCLUDED.reset_value,"
                "valid_until=EXCLUDED.valid_until,\n"
                "            observation_kind='present';",
            ),
        ),
    )
    # Use a separately unique numeric tail; never rewrite the absent branch.
    amend(
        "complete_password_revalidation(uuid,text,numeric,bigint,timestamptz,bytea)",
        (
            (
                "    UPDATE gmi.password_revalidation_requests "
                "SET outcome='observed',\n"
                "        decision_at=stamp,received_at=p_received,"
                "reset_value=p_value,digest=p_digest",
                "    UPDATE gmi.password_revalidation_requests "
                "SET outcome='observed',\n"
                "        observation_kind='present',\n"
                "        decision_at=stamp,received_at=p_received,"
                "reset_value=p_value,digest=p_digest",
            ),
        ),
    )
    amend(
        "confirm_password_revalidation(uuid)",
        (
            (
                "    IF r.outcome<>'observed' OR r.valid_until<=stamp OR NOT EXISTS(",
                """    IF NOT EXISTS(SELECT 1 FROM gmi.external_identities i
        JOIN gmi.password_security_policy s ON s.singleton=1 AND s.issuer=i.issuer
        WHERE i.external_identity_id=r.external_identity_id
            AND i.user_id=r.owner_user_id)
        OR (SELECT count(*) FROM gmi.external_identities
            WHERE user_id=r.owner_user_id)<>1
        OR (r.observation_kind='absent' AND NOT
            gmi.password_absence_eligible(r.owner_user_id,r.external_identity_id))
    THEN RETURN false; END IF; /* typed_absence_r5na0027 */
    IF r.outcome<>'observed' OR r.valid_until<=stamp OR NOT EXISTS(""",
            ),
        ),
    )


def _signals() -> None:
    amend(
        "apply_password_change(uuid,bytea,text,text,text,text,text,text,numeric,bigint,timestamptz,timestamptz)",
        (
            (
                "    SELECT i.user_id INTO owner_id FROM gmi.external_identities i",
                "    PERFORM "
                "pg_advisory_xact_lock(hashtextextended(p_issuer||chr(10)||p_subject,27));\n"
                "    SELECT i.user_id INTO owner_id FROM gmi.external_identities i",
            ),
            (
                "    INSERT INTO gmi.password_change_receipts "
                "VALUES('auth0-post-change-password-v1',",
                "    INSERT INTO "
                "gmi.password_change_signals(identity_key,first_seen_at)\n"
                "        VALUES(sha256(convert_to(p_issuer||chr(10)||p_subject,"
                "'UTF8')),stamp)\n"
                "        ON CONFLICT DO NOTHING;\n"
                "    INSERT INTO gmi.password_change_receipts "
                "VALUES('auth0-post-change-password-v1',",
            ),
        ),
    )


def _binding() -> None:
    amend(
        "activate_verified_self_registered_account(uuid,text,text,bigint,bigint,bigint,"
        "uuid,uuid,uuid,bytea,bytea,jsonb,timestamptz,uuid,uuid,uuid,uuid,uuid)",
        (
            (
                "    audit_id_collision boolean;",
                "    audit_id_collision boolean;\n"
                "    staged gmi.password_first_bindings%ROWTYPE;\n"
                "    absence_enabled boolean;",
            ),
            (
                "    PERFORM pg_catalog.pg_advisory_xact_lock(p_identity_lock_key);",
                """    absence_enabled := (
        gmi.password_revalidation_state()->>'absence_request_id') IS NOT NULL;
    PERFORM pg_advisory_xact_lock(hashtextextended(
        attempt.provider_issuer||chr(10)||p_provider_subject,27));
    SELECT * INTO staged FROM gmi.password_first_bindings
        WHERE owner_user_id=p_user_id;
    IF staged.owner_user_id IS NOT NULL AND (
        staged.external_identity_id<>p_external_identity_id
        OR staged.authorization_attempt_id<>p_authorization_attempt_id
        OR staged.replay_digest<>p_activation_replay_digest
        OR staged.session_id<>p_session_id OR staged.bound_at<>p_observed_at)
    THEN RAISE EXCEPTION 'First binding conflict.' USING ERRCODE='23505'; END IF;
    PERFORM pg_catalog.pg_advisory_xact_lock(p_identity_lock_key);""",
            ),
            (
                "    ELSIF subject_identity.external_identity_id IS NOT NULL THEN",
                """    ELSIF staged.owner_user_id IS NOT NULL THEN
        IF subject_identity.external_identity_id IS DISTINCT FROM p_external_identity_id
            OR subject_identity.user_id IS DISTINCT FROM p_user_id
            OR subject_identity.normalized_email IS DISTINCT FROM p_normalized_email
            OR NOT subject_identity.email_verified
            OR email_identity.external_identity_id IS NOT NULL
            OR NOT EXISTS(SELECT 1 FROM gmi.users WHERE users.user_id=p_user_id
                AND status='active' AND deleted_at IS NULL AND role='user')
            OR session_collision_count<>0 OR NOT absence_enabled
        THEN local_failure_reason:='account_unavailable'; END IF;
    ELSIF subject_identity.external_identity_id IS NOT NULL THEN""",
            ),
            (
                "        INSERT INTO gmi.users (",
                "        IF staged.owner_user_id IS NULL THEN\n"
                "        INSERT INTO gmi.users (",
            ),
            (
                "        INSERT INTO gmi.application_sessions (",
                """        IF absence_enabled THEN
            INSERT INTO gmi.password_first_bindings VALUES(
                p_user_id,p_external_identity_id,p_authorization_attempt_id,
                p_activation_replay_digest,p_session_id,p_observed_at,
                sha256(convert_to(attempt.provider_issuer||chr(10)||p_provider_subject,'UTF8')));
        END IF;
        END IF;
        IF absence_enabled AND staged.owner_user_id IS NULL THEN
            RETURN QUERY SELECT 'binding_ready'::text,p_authorization_attempt_id,
                p_user_id,p_external_identity_id,NULL::uuid,p_observed_at,
                NULL::timestamptz,NULL::timestamptz,NULL::timestamptz,false;
            RETURN;
        END IF;
        INSERT INTO gmi.application_sessions (""",
            ),
        ),
    )


def downgrade() -> None:
    raise RuntimeError("Password observation state requires a reviewed forward repair.")
