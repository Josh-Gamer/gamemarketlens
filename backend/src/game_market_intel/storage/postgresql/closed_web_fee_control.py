"""One audited operator switch for periodic closed-task accounting reads."""

# Installed SQL is included in the catalog fingerprint.
# ruff: noqa: E501
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

AUDIT = """
CREATE TABLE gmi.closed_web_fee_changes (
    request_id uuid PRIMARY KEY,
    expected boolean NOT NULL,
    enabled boolean NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    operator_sha256 text NOT NULL CHECK(operator_sha256 ~ '^[0-9a-f]{64}$'),
    CHECK(expected<>enabled)
);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_closed_web_fee_followup(p_request uuid,p_expected boolean,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $control$
DECLARE prior gmi.closed_web_fee_changes%ROWTYPE; current_value boolean; actor text;
BEGIN
__GUARD__
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR p_expected IS NULL OR p_enabled IS NULL OR p_expected=p_enabled
    THEN RAISE EXCEPTION 'Invalid financial recovery configuration.'; END IF;
    actor:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    SELECT enabled INTO STRICT current_value FROM gmi.closed_web_fee_control
       WHERE singleton=1 FOR UPDATE;
    SELECT * INTO prior FROM gmi.closed_web_fee_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF (prior.expected,prior.enabled,prior.operator_sha256)
           IS DISTINCT FROM (p_expected,p_enabled,actor)
        THEN RAISE EXCEPTION 'Financial recovery configuration replay differs.'; END IF;
        RETURN prior.enabled;
    END IF;
    IF current_value<>p_expected THEN RAISE EXCEPTION 'Financial recovery configuration changed.'; END IF;
    UPDATE gmi.closed_web_fee_control SET enabled=p_enabled,next_scan_at=clock_timestamp()
        WHERE singleton=1;
    INSERT INTO gmi.closed_web_fee_changes(request_id,expected,enabled,operator_sha256)
        VALUES(p_request,p_expected,p_enabled,actor);
    RETURN p_enabled;
END $control$;
""".replace("__GUARD__", OPERATOR_GUARD)
