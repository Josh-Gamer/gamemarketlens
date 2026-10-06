"""Append-only operator closure of known stages; unknown provider usage stays held."""

DDL = """
CREATE TABLE gmi.strategy_recoveries (
    run_id uuid PRIMARY KEY REFERENCES gmi.strategy_attempts(run_id) ON DELETE RESTRICT,
    prior_state jsonb NOT NULL CHECK(jsonb_typeof(prior_state)='object'
        AND octet_length(prior_state::text)<=32768),
    recovered_at timestamptz NOT NULL CHECK(isfinite(recovered_at)),
    released_units bigint NOT NULL CHECK(released_units>=0)
);
"""

RECOVER = """
CREATE FUNCTION gmi.recover_strategy(p_run uuid,p_updated timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $strategy_recover$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    configuration gmi.strategy_control%ROWTYPE;
    item gmi.strategy_attempts%ROWTYPE;
    receipt gmi.strategy_recoveries%ROWTYPE;
    stamp timestamptz;
    released bigint;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_run IS NULL OR p_updated IS NULL OR NOT isfinite(p_updated)
    THEN RAISE EXCEPTION 'Strategic recovery review unavailable.'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO item FROM gmi.strategy_attempts WHERE run_id=p_run;
    IF control.singleton IS NULL OR item.run_id IS NULL
    THEN RAISE EXCEPTION 'Strategic recovery unavailable.'; END IF;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=item.owner_user_id FOR UPDATE;
    SELECT * INTO configuration FROM gmi.strategy_control
        WHERE owner_user_id=item.owner_user_id FOR UPDATE;
    IF account.owner_user_id IS NULL OR configuration.owner_user_id IS NULL
       OR configuration.enabled
    THEN RAISE EXCEPTION 'Close strategic admission before recovery.'; END IF;
    SELECT * INTO receipt FROM gmi.strategy_recoveries WHERE run_id=p_run;
    IF FOUND THEN
        IF (receipt.prior_state->>'updated_at')::timestamptz IS DISTINCT FROM p_updated
        THEN RAISE EXCEPTION 'Strategic recovery review changed.'; END IF;
        RETURN to_jsonb(receipt);
    END IF;
    IF item.updated_at IS DISTINCT FROM p_updated OR item.slot_released
       OR item.artifact_sha256 IS NOT NULL
       OR 'dispatched' IN (item.synthesis_state,item.review_state)
    THEN RAISE EXCEPTION 'Strategic recovery requires known undispatched or settled roles.';
    END IF;
    released:=CASE item.synthesis_state WHEN 'reserved' THEN item.synthesis_reserved ELSE 0 END
        +CASE item.review_state WHEN 'reserved' THEN item.review_reserved ELSE 0 END;
    IF control.active_count<1 OR account.active_count<1
       OR control.held_units<released OR account.held_units<released
    THEN RAISE EXCEPTION 'Strategic recovery accounting unavailable.'; END IF;
    stamp:=greatest(clock_timestamp(),item.updated_at);
    INSERT INTO gmi.strategy_recoveries(run_id,prior_state,recovered_at,released_units)
        VALUES(p_run,to_jsonb(item)-ARRAY['session_id','credential_digest','session_policy'],
            stamp,released) RETURNING * INTO receipt;
    UPDATE gmi.strategy_attempts SET state='failed',slot_released=true,updated_at=stamp,
        synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released' ELSE synthesis_state END,
        review_state=CASE review_state WHEN 'reserved' THEN 'released' ELSE review_state END
        WHERE run_id=p_run;
    UPDATE gmi.research_cost_control SET held_units=held_units-released,
        active_count=active_count-1 WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units-released,
        active_count=active_count-1 WHERE owner_user_id=item.owner_user_id;
    RETURN to_jsonb(receipt);
END;
$strategy_recover$;
"""  # noqa: E501
