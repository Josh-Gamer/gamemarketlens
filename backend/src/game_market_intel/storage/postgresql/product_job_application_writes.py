"""Fence direct daily-journal application writes, preserving restricted recovery.

The invoker trigger observes the actual executing role. Only existing restricted
SECURITY DEFINER operations owned by the no-login function role bypass the fresh
application gate; runtime callers cannot assume that role or create functions.
"""

# Reviewed fixed SQL literals.
# ruff: noqa: E501
REQUIRE_SIGNATURE = "require_product_job_application_write(uuid,uuid)"
GUARD_SIGNATURE = "product_job_daily_write_guard()"

REQUIRE = """
CREATE FUNCTION gmi.require_product_job_application_write(p_owner uuid,p_request uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $job_application_write$
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR p_owner IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product application write authorization unavailable.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.product_jobs
        WHERE owner_user_id=p_owner AND request_id=p_request)
    THEN RETURN gmi.require_product_job_execution(p_owner,p_request,true); END IF;
    -- Existing historical journals retain their own guards and recovery policy.
    RETURN true;
END;
$job_application_write$;
"""

GUARD = """
CREATE FUNCTION gmi.product_job_daily_write_guard()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $job_daily_write$
BEGIN
    IF current_user<>'gmi_auth_function_owner' THEN
        PERFORM gmi.require_product_job_application_write(OLD.owner_user_id,OLD.attempt_id);
    END IF;
    RETURN NEW;
END;
$job_daily_write$;
"""

TRIGGER = """
CREATE TRIGGER product_job_daily_write_guard
BEFORE UPDATE ON gmi.daily_product_attempts
FOR EACH ROW EXECUTE FUNCTION gmi.product_job_daily_write_guard();
"""
