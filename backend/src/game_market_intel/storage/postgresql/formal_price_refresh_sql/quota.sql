-- Internal to the session-checked selection and source-turn functions. The
-- short policy lock is released at commit before any scheduler or network wait.
CREATE FUNCTION gmi.price_refresh_quota(
    who uuid, op_id uuid, intent text, claim_until timestamptz
) RETURNS TABLE (outcome text, retry_at timestamptz)
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, gmi, pg_temp AS $quota$
DECLARE
    is_enabled boolean;
    checked_at timestamptz;
    own_slot gmi.price_refresh_capacity%ROWTYPE;
    free_slot smallint;
BEGIN
    IF who IS NULL OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id', true), '')::uuid
       OR op_id IS NULL OR intent IS NULL OR intent NOT IN ('check', 'reserve', 'dispatch', 'release') THEN
        RAISE EXCEPTION 'Invalid price capacity operation';
    END IF;
    IF intent = 'check' THEN
        SELECT enabled INTO STRICT is_enabled FROM gmi.price_refresh_policy WHERE singleton = 1;
    ELSE
        SELECT enabled INTO STRICT is_enabled FROM gmi.price_refresh_policy WHERE singleton = 1 FOR UPDATE;
    END IF;
    checked_at := clock_timestamp();

    SELECT c.* INTO own_slot FROM gmi.price_refresh_capacity c
        WHERE c.owner_id = who AND c.available_at > checked_at;
    IF intent = 'release' THEN
        -- A cancelled or expired pre-dispatch claim can be freed safely.
        UPDATE gmi.price_refresh_capacity SET owner_id = NULL, operation = NULL,
            available_at = NULL, dispatched_at = NULL
        WHERE owner_id = who AND operation = op_id AND dispatched_at IS NULL;
        RETURN QUERY SELECT 'released'::text, NULL::timestamptz;
        RETURN;
    END IF;
    IF NOT is_enabled THEN
        RETURN QUERY SELECT 'disabled'::text, NULL::timestamptz;
        RETURN;
    END IF;
    IF intent = 'dispatch' THEN
        IF own_slot.operation IS DISTINCT FROM op_id OR own_slot.dispatched_at IS NOT NULL THEN
            RAISE EXCEPTION 'Price dispatch lacks an unused current reservation';
        END IF;
        UPDATE gmi.price_refresh_capacity SET dispatched_at = checked_at,
            available_at = checked_at + interval '24 hours' WHERE slot = own_slot.slot;
        RETURN QUERY SELECT 'dispatched'::text, NULL::timestamptz;
        RETURN;
    END IF;
    IF own_slot.slot IS NOT NULL THEN
        IF own_slot.operation = op_id THEN
            RETURN QUERY SELECT CASE WHEN own_slot.dispatched_at IS NULL THEN 'reserved' ELSE 'dispatched' END,
                                NULL::timestamptz;
        ELSE
            RETURN QUERY SELECT 'limited'::text, own_slot.available_at;
        END IF;
        RETURN;
    END IF;

    -- Reuse the owner's expired slot first to preserve the single-owner key.
    SELECT slot INTO free_slot FROM gmi.price_refresh_capacity
        WHERE available_at IS NULL OR available_at <= checked_at
        ORDER BY (owner_id IS NOT DISTINCT FROM who) DESC, slot LIMIT 1;
    IF free_slot IS NULL THEN
        RETURN QUERY SELECT 'limited'::text, min(c.available_at) FROM gmi.price_refresh_capacity c;
        RETURN;
    END IF;
    IF intent = 'check' THEN
        RETURN QUERY SELECT 'eligible'::text, NULL::timestamptz;
        RETURN;
    END IF;
    IF claim_until IS NULL OR NOT isfinite(claim_until) OR claim_until <= checked_at
       OR claim_until > checked_at + interval '30 minutes' THEN
        RAISE EXCEPTION 'Invalid price reservation deadline';
    END IF;
    UPDATE gmi.price_refresh_capacity SET owner_id = who, operation = op_id,
        available_at = claim_until, dispatched_at = NULL WHERE slot = free_slot;
    RETURN QUERY SELECT 'reserved'::text, NULL::timestamptz;
END;
$quota$;
REVOKE ALL ON FUNCTION gmi.price_refresh_quota(uuid,uuid,text,timestamptz) FROM PUBLIC;
