"""Operator-only supplier allowance configuration for the inactive SC47 candidate.

The existing private helper owns validation, revisions, audit and retained usage.
This wrapper grants no direct table access, dispatch right or new account role.
"""

SIGNATURE = "configure_official_web_allowance(integer,bytea)"
CONFIGURE = """
CREATE FUNCTION gmi.configure_official_web_allowance(p_expected integer,p_content bytea)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_allowance_operator$
BEGIN
    RETURN gmi.configure_official_web_allowance_internal(
        NULLIF(current_setting('app.operator_user_id',true),'')::uuid,
        p_expected,p_content);
END;
$web_allowance_operator$;
"""
