"""Operator-only switch for prospective ended jobs. Resuming preserves the first cutoff."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

# ruff: noqa: E501

CONFIGURE = """
CREATE FUNCTION gmi.configure_model_followup(p_request uuid,p_expected boolean,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $control$
DECLARE item gmi.model_followup_control%ROWTYPE; replay gmi.model_followup_changes%ROWTYPE;
BEGIN
__GUARD__
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO STRICT item FROM gmi.model_followup_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO replay FROM gmi.model_followup_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF replay.prior_enabled IS DISTINCT FROM p_expected OR replay.enabled IS DISTINCT FROM p_enabled
        THEN RAISE EXCEPTION 'Follow-up configuration replay differs.'; END IF;
        RETURN replay.enabled;
    END IF;
    IF p_request IS NULL OR p_expected IS NULL OR p_enabled IS NULL OR p_expected=p_enabled
       OR item.enabled<>p_expected OR EXISTS(SELECT 1 FROM gmi.model_followup_reads WHERE finished_at IS NULL AND expires_at>clock_timestamp())
       OR EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
    THEN RAISE EXCEPTION 'Close and drain before changing follow-up recovery.'; END IF;
    UPDATE gmi.model_followup_control SET enabled=p_enabled,
        enabled_from=CASE WHEN p_enabled THEN coalesce(enabled_from,clock_timestamp()) ELSE enabled_from END WHERE singleton=1;
    INSERT INTO gmi.model_followup_changes(request_id,prior_enabled,enabled,actor_sha256)
        VALUES(p_request,p_expected,p_enabled,encode(sha256(convert_to(session_user,'UTF8')),'hex'));
    RETURN p_enabled;
END $control$;
""".replace("__GUARD__", OPERATOR_GUARD)
