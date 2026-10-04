"""Eight durable designated-account slots; installation enrolls no identities."""

TABLES = ("designated_test_accounts", "test_account_events")
FUNCTIONS = (
    "configure_test_account",
    "designated_test_account",
    "read_public_product_policy",
)

DDL = """
CREATE TABLE gmi.designated_test_accounts (
    slot smallint PRIMARY KEY CHECK(slot BETWEEN 1 AND 8),
    owner_user_id uuid NOT NULL UNIQUE REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    external_identity_id uuid NOT NULL UNIQUE,
    issuer text NOT NULL CHECK(octet_length(issuer) BETWEEN 1 AND 2048),
    subject text NOT NULL CHECK(octet_length(subject) BETWEEN 1 AND 512),
    enabled boolean NOT NULL,
    granted_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(granted_at)),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(updated_at)),
    CHECK(updated_at>=granted_at),
    UNIQUE(issuer,subject)
);
CREATE TABLE gmi.test_account_events (
    event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slot smallint NOT NULL REFERENCES gmi.designated_test_accounts(slot) ON DELETE RESTRICT,
    enabled boolean NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(recorded_at))
);
"""  # noqa: E501

MEMBER = """
CREATE FUNCTION gmi.designated_test_account(p_owner uuid)
RETURNS boolean LANGUAGE sql STABLE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $test_member$
    SELECT EXISTS (
        SELECT 1 FROM gmi.designated_test_accounts m
        JOIN gmi.users u ON u.user_id=m.owner_user_id
        JOIN gmi.external_identities e ON e.user_id=u.user_id
        WHERE m.owner_user_id=p_owner AND m.enabled
          AND u.status='active' AND u.deleted_at IS NULL AND e.email_verified
          AND e.external_identity_id=m.external_identity_id
          AND e.issuer=m.issuer AND e.subject=m.subject)
$test_member$;
"""

READ = """
CREATE FUNCTION gmi.read_public_product_policy(p_owner uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $product_read$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
        OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        OR NOT EXISTS(SELECT 1 FROM gmi.users WHERE user_id=p_owner
            AND status='active' AND deleted_at IS NULL)
    THEN RAISE EXCEPTION 'Account product policy unavailable.'; END IF;
    RETURN jsonb_build_object('version','designated-test-accounts-v1',
        'owner_user_id',p_owner,
        'designated_test_account',gmi.designated_test_account(p_owner),
        'enrolled_test_account',EXISTS(SELECT 1 FROM gmi.designated_test_accounts
            WHERE owner_user_id=p_owner));
END;
$product_read$;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_test_account(
    p_action text,p_slot integer,p_owner uuid,p_identity uuid,
    p_issuer text,p_subject text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $test_configure$
DECLARE
    binding gmi.external_identities%ROWTYPE;
    member gmi.designated_test_accounts%ROWTYPE;
    desired boolean;
BEGIN
    IF p_action IS NULL OR p_action NOT IN ('grant','revoke','inspect')
       OR p_slot IS NULL OR p_slot NOT BETWEEN 1 AND 8
       OR p_owner IS NULL OR p_identity IS NULL
       OR p_issuer IS NULL OR p_subject IS NULL
       OR octet_length(p_issuer) NOT BETWEEN 1 AND 2048
       OR octet_length(p_subject) NOT BETWEEN 1 AND 512
    THEN RAISE EXCEPTION 'Test account configuration unavailable.'; END IF;
    -- Same owner lock as report publication; policy cannot change mid-publication.
    PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Test account owner unavailable.'; END IF;
    SELECT * INTO binding FROM gmi.external_identities WHERE user_id=p_owner;
    IF NOT FOUND OR binding.external_identity_id<>p_identity
       OR binding.issuer<>p_issuer OR binding.subject<>p_subject
    THEN RAISE EXCEPTION 'Test account binding differs.'; END IF;
    IF p_action='grant' AND (
        NOT binding.email_verified OR NOT EXISTS(SELECT 1 FROM gmi.users
            WHERE user_id=p_owner AND status='active' AND deleted_at IS NULL))
    THEN RAISE EXCEPTION 'Test account identity is not active and verified.'; END IF;
    IF p_action='grant' THEN
        INSERT INTO gmi.designated_test_accounts(
            slot,owner_user_id,external_identity_id,issuer,subject,enabled)
        VALUES(p_slot,p_owner,p_identity,p_issuer,p_subject,false)
        ON CONFLICT DO NOTHING;
    END IF;
    SELECT * INTO member FROM gmi.designated_test_accounts WHERE slot=p_slot FOR UPDATE;
    IF NOT FOUND OR member.owner_user_id<>p_owner
       OR member.external_identity_id<>p_identity
       OR member.issuer<>p_issuer OR member.subject<>p_subject
    THEN RAISE EXCEPTION 'Test account slot differs.'; END IF;
    IF p_action='inspect' THEN
        RETURN jsonb_build_object('outcome','inspected','slot',p_slot,
            'enabled',member.enabled,'eligible',gmi.designated_test_account(p_owner));
    END IF;
    desired:=(p_action='grant');
    IF member.enabled IS DISTINCT FROM desired THEN
        UPDATE gmi.designated_test_accounts SET enabled=desired,
            updated_at=clock_timestamp() WHERE slot=p_slot;
        INSERT INTO gmi.test_account_events(slot,enabled) VALUES(p_slot,desired);
    END IF;
    RETURN jsonb_build_object('outcome','configured','slot',p_slot,'enabled',desired);
END;
$test_configure$;
"""  # noqa: E501
