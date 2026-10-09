"""Versioned public product policy; no defaults or implicit activation.

The operator changes only future admission policy. Existing reservations, usage,
shared fees, queue slots and designated-account membership are not rewritten.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

TABLE = "daily_product_policy_changes"
SIGNATURE = "configure_daily_product_policy(uuid,text,jsonb,text)"

DDL = """
CREATE TABLE gmi.daily_product_policy_changes (
    request_id uuid PRIMARY KEY
        CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    previous_version text REFERENCES gmi.daily_product_policies(version),
    next_version text NOT NULL REFERENCES gmi.daily_product_policies(version),
    limits jsonb NOT NULL,
    reason text NOT NULL CHECK(reason IN('initial','revision','restore')),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    receipt jsonb NOT NULL,
    CHECK(jsonb_typeof(limits)='object' AND octet_length(limits::text)<=2048),
    CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096)
);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_daily_product_policy(
    p_request uuid,p_expected text,p_limits jsonb,p_reason text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_policy$
DECLARE
    prior gmi.daily_product_policy_changes%ROWTYPE;
    active text;
    version_name text;
    actor_hash text;
    key text;
    saved jsonb;
    result jsonb;
    changed_at timestamptz;
BEGIN
__GUARD__
    IF p_limits IS NULL OR jsonb_typeof(p_limits)<>'object'
       OR octet_length(p_limits::text)>2048
       OR p_reason IS NULL OR p_reason NOT IN('initial','revision','restore')
       OR (p_expected IS NOT NULL
           AND p_expected !~ '^[a-z0-9][a-z0-9_.-]{0,63}$')
    THEN RAISE EXCEPTION 'Daily product policy input unavailable.'; END IF;
    IF (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(p_limits) k)
       IS DISTINCT FROM ARRAY[
           'paid_attempts','risk_units','successful_reports','timezone','version']
       OR jsonb_typeof(p_limits->'version') IS DISTINCT FROM 'string'
       OR p_limits->>'version' !~ '^[a-z0-9][a-z0-9_.-]{0,63}$'
       OR p_limits->>'timezone' IS DISTINCT FROM 'UTC'
    THEN RAISE EXCEPTION 'Daily product policy format unavailable.'; END IF;
    FOREACH key IN ARRAY ARRAY['successful_reports','paid_attempts','risk_units'] LOOP
        IF jsonb_typeof(p_limits->key) IS DISTINCT FROM 'number'
           OR (p_limits->>key) !~ '^(0|[1-9][0-9]{0,15})$'
        THEN RAISE EXCEPTION 'Daily product limit unavailable.'; END IF;
    END LOOP;
    IF (p_limits->>'successful_reports')::bigint>1000000
       OR (p_limits->>'paid_attempts')::bigint>1000000
       OR (p_limits->>'risk_units')::bigint>9000000000000000
    THEN RAISE EXCEPTION 'Daily product limit exceeds supported range.'; END IF;
    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    SELECT active_version INTO active FROM gmi.daily_product_control
        WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Daily product control unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.daily_product_policy_changes
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.previous_version IS DISTINCT FROM p_expected
           OR prior.limits IS DISTINCT FROM p_limits
           OR prior.reason IS DISTINCT FROM p_reason
           OR prior.actor_sha256 IS DISTINCT FROM actor_hash
        THEN RAISE EXCEPTION 'Daily product request conflict.'; END IF;
        -- Replays return the original receipt; they cannot reactivate old policy.
        RETURN prior.receipt;
    END IF;
    IF active IS DISTINCT FROM p_expected
    THEN RAISE EXCEPTION 'Daily product version conflict.'; END IF;
    version_name:=p_limits->>'version';
    SELECT limits INTO saved FROM gmi.daily_product_policies
        WHERE version=version_name;
    IF FOUND AND saved IS DISTINCT FROM p_limits
    THEN RAISE EXCEPTION 'Daily product version is immutable.'; END IF;
    INSERT INTO gmi.daily_product_policies(version,limits)
        VALUES(version_name,p_limits) ON CONFLICT(version) DO NOTHING;
    changed_at:=clock_timestamp();
    UPDATE gmi.daily_product_control SET active_version=version_name WHERE singleton=1;
    result:=jsonb_build_object(
        'request_id',p_request,'previous_version',active,'next_version',version_name,
        'limits',p_limits,'reason',p_reason,'actor_sha256',actor_hash,
        'occurred_at',changed_at);
    INSERT INTO gmi.daily_product_policy_changes(
        request_id,previous_version,next_version,limits,reason,
        actor_sha256,occurred_at,receipt)
    VALUES(p_request,active,version_name,p_limits,p_reason,actor_hash,changed_at,result);
    RETURN result;
END;
$daily_policy$;
"""


def configure_statement() -> str:
    guard = replace_once(
        OPERATOR_GUARD,
        "Model cost calibration unavailable.",
        "Daily product configuration unavailable.",
    )
    guard = replace_once(
        guard,
        "Model cost calibration request unavailable.",
        "Daily product configuration request unavailable.",
    )
    return replace_once(CONFIGURE, "__GUARD__", guard)


def security_statements() -> tuple[str, ...]:
    statements = [
        f"ALTER TABLE gmi.{TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{TABLE} FROM PUBLIC",
        f"GRANT SELECT ON gmi.{TABLE} TO gmi_operator_runtime",
        f"CREATE POLICY {TABLE}_operator ON gmi.{TABLE} "
        "FOR SELECT TO gmi_operator_runtime USING(true)",
    ]
    for table in ("daily_product_policies", "daily_product_control", TABLE):
        permissions = (
            "SELECT,UPDATE" if table == "daily_product_control" else "SELECT,INSERT"
        )
        statements.extend(
            (
                f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY {table}_functions ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    return tuple(statements)
