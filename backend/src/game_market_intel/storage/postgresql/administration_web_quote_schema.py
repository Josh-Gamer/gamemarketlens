"""Inactive management boundary for an immutable, already-posted web overage.

Only the dedicated operator runtime may use these wrappers. The current admin
identity/grant/session and five-minute sensitive-auth guard remain authoritative.
No new call, allowance, daily/shared budget, original quote or receipt is changed.
The frozen successor must install the listed functions and exact ACL additions.
"""
# Reviewed fixed SQL only.
# ruff: noqa: E501

REVIEW_SIGNATURE = "review_administration_web_quote(uuid,uuid,uuid,bytea)"
READ_SIGNATURE = "read_administration_web_quote_review(uuid,uuid,uuid,text)"
FUNCTION_SIGNATURES = (REVIEW_SIGNATURE, READ_SIGNATURE)

REVIEW = """
CREATE FUNCTION gmi.review_administration_web_quote(
    p_actor uuid,p_owner uuid,p_operation uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_review$
DECLARE previous_owner text; previous_operator text; result bytea;
BEGIN
    previous_owner:=current_setting('app.current_user_id',true);
    previous_operator:=current_setting('app.operator_user_id',true);
    IF p_actor IS NULL OR p_owner IS NULL OR p_operation IS NULL
       OR p_actor='00000000-0000-0000-0000-000000000000'
       OR p_owner='00000000-0000-0000-0000-000000000000'
       OR p_operation='00000000-0000-0000-0000-000000000000'
       OR p_actor IS DISTINCT FROM NULLIF(previous_owner,'')::uuid
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
    THEN RAISE EXCEPTION 'Web review authorization unavailable.' USING ERRCODE='42501'; END IF;
    -- Same policy -> shared cost -> ordered owners order as manual recovery.
    -- Both actor and target are locked before the guard locks the actor.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web review accounting unavailable.'; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,p_owner) ORDER BY user_id FOR UPDATE;
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    -- Private helper requires the target owner; this is not a new login or
    -- dispatch permission. Restore both settings before returning to the caller.
    BEGIN
        PERFORM set_config('app.current_user_id',p_owner::text,true);
        PERFORM set_config('app.operator_user_id',p_actor::text,true);
        result:=gmi.review_official_web_quote_internal(p_owner,p_operation,p_actor,p_content);
        PERFORM set_config('app.current_user_id',COALESCE(previous_owner,''),true);
        PERFORM set_config('app.operator_user_id',COALESCE(previous_operator,''),true);
    EXCEPTION WHEN OTHERS THEN
        -- The subtransaction has restored its settings and all helper writes.
        RAISE;
    END;
    RETURN result;
END;
$admin_web_review$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_web_quote_review(
    p_actor uuid,p_owner uuid,p_operation uuid,p_replacement text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_read$
DECLARE result bytea;
BEGIN
    IF p_actor IS NULL OR p_owner IS NULL OR p_operation IS NULL
       OR p_owner='00000000-0000-0000-0000-000000000000'
       OR p_operation='00000000-0000-0000-0000-000000000000'
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_replacement IS NULL OR p_replacement !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Web review observation unavailable.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.administration_guard(p_actor,'observe');
    SELECT a.content INTO result FROM gmi.official_web_quote_reviews a
      JOIN gmi.official_web_collection_records r USING(operation_id)
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation
        AND a.replacement_sha256=p_replacement;
    RETURN result;
END;
$admin_web_read$;
"""

FUNCTIONS = (REVIEW, READ)


def security_statements() -> tuple[str, ...]:
    # Helpers remain private. Only a no-login definer gains the exact existing
    # administration guard, not direct access to management identity tables.
    statements = [
        "GRANT EXECUTE ON FUNCTION gmi.administration_guard(uuid,text) "
        "TO gmi_auth_function_owner",
    ]
    for signature in FUNCTION_SIGNATURES:
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime",
            )
        )
    return tuple(statements)
