"""Operator closure of known translation stages; unknown dispatch stays held."""

RECOVER = """
CREATE FUNCTION gmi.recover_report_translation(
    p_attempt uuid,p_expected_progress text,p_expected_updated_at timestamptz
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_recover$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    configuration gmi.report_translation_control%ROWTYPE;
    item gmi.report_translation_attempts%ROWTYPE;
    receipt gmi.report_translation_recoveries%ROWTYPE;
    stamp timestamptz;
    released bigint:=0;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_attempt IS NULL OR p_expected_progress IS NULL
       OR p_expected_progress NOT IN ('reserved','settled')
       OR p_expected_updated_at IS NULL OR NOT isfinite(p_expected_updated_at)
    THEN RAISE EXCEPTION 'Translation recovery review unavailable.'; END IF;
    -- The global row fences dispatch/publication before examining the receipt.
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO item FROM gmi.report_translation_attempts WHERE attempt_id=p_attempt;
    IF control.singleton IS NULL OR item.attempt_id IS NULL
    THEN RAISE EXCEPTION 'Translation recovery unavailable.'; END IF;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=item.owner_user_id FOR UPDATE;
    SELECT * INTO configuration FROM gmi.report_translation_control
        WHERE singleton=1 FOR UPDATE;
    IF account.owner_user_id IS NULL OR configuration.singleton IS NULL
       OR configuration.enabled
    THEN RAISE EXCEPTION 'Close translation admission before recovery.'; END IF;
    SELECT * INTO receipt FROM gmi.report_translation_recoveries WHERE attempt_id=p_attempt;
    IF FOUND THEN
        IF receipt.prior_progress IS DISTINCT FROM p_expected_progress
           OR receipt.prior_updated_at IS DISTINCT FROM p_expected_updated_at
        THEN RAISE EXCEPTION 'Translation recovery review changed.'; END IF;
        RETURN to_jsonb(receipt);
    END IF;
    IF item.progress IS DISTINCT FROM p_expected_progress
       OR item.updated_at IS DISTINCT FROM p_expected_updated_at
       OR item.slot_released OR item.artifact_sha256 IS NOT NULL
    THEN RAISE EXCEPTION 'Translation recovery review changed.'; END IF;
    IF item.progress='reserved' THEN released:=item.reserved_units; END IF;
    IF control.active_count<1 OR account.active_count<1
       OR control.held_units<released OR account.held_units<released
    THEN RAISE EXCEPTION 'Translation recovery accounting unavailable.'; END IF;
    stamp:=greatest(clock_timestamp(),item.updated_at);
    INSERT INTO gmi.report_translation_recoveries(
        attempt_id,prior_progress,prior_updated_at,recovered_at,
        prior_reserved_units,prior_settled_usd_nano)
    VALUES(p_attempt,item.progress,item.updated_at,stamp,
        item.reserved_units,item.settled_usd_nano)
    RETURNING * INTO receipt;
    UPDATE gmi.report_translation_attempts SET
        progress=CASE item.progress WHEN 'reserved' THEN 'failed_before_dispatch'
            ELSE 'failed_after_settlement' END,
        updated_at=stamp,slot_released=true WHERE attempt_id=p_attempt;
    UPDATE gmi.research_cost_control SET held_units=held_units-released,
        active_count=active_count-1 WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units-released,
        active_count=active_count-1 WHERE owner_user_id=item.owner_user_id;
    -- Never settle an unknown request, refund known usage, or modify report bytes.
    RETURN to_jsonb(receipt);
END;
$translation_recover$;
"""  # noqa: E501
