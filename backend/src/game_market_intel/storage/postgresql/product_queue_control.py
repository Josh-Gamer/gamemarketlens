"""Operator-only finite queue configuration; existing production is untouched."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

# Fixed reviewed SQL definitions; never request-built identifiers.
# ruff: noqa: E501
READ_SIGNATURE = "read_product_queue_control(uuid)"
CONFIGURE_SIGNATURE = "configure_product_queue_control(uuid,integer,jsonb)"
_GUARD = OPERATOR_GUARD.replace("Model cost calibration", "Product queue control")

READ = """
CREATE FUNCTION gmi.read_product_queue_control(p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $read_queue_control$
DECLARE result jsonb;
BEGIN
__GUARD__
    SELECT to_jsonb(c)-'singleton' INTO result FROM gmi.product_queue_control c WHERE singleton=1;
    IF result IS NULL THEN RAISE EXCEPTION 'Product queue control unavailable.'; END IF;
    RETURN result;
END;
$read_queue_control$;
""".replace("__GUARD__", _GUARD)

CONFIGURE = """
CREATE FUNCTION gmi.configure_product_queue_control(p_request uuid,p_expected integer,p_config jsonb)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $configure_queue_control$
DECLARE prior gmi.product_job_events%ROWTYPE; current gmi.product_queue_control%ROWTYPE;
    configured gmi.product_queue_control%ROWTYPE; field text; result jsonb;
BEGIN
__GUARD__
    IF p_expected IS NULL OR p_expected<1 OR p_expected>=2147483647
       OR p_config IS NULL OR octet_length(p_config::text)>4096
       OR jsonb_typeof(p_config) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(p_config))<>10
       OR p_config-ARRAY['revision','accepting','claiming','maximum_nonterminal',
            'maximum_progress','accepted_per_minute','accepted_per_owner_minute',
            'wait_seconds','lease_seconds','recovery_batch']<>'{}'::jsonb
       OR jsonb_typeof(p_config->'accepting') IS DISTINCT FROM 'boolean'
       OR jsonb_typeof(p_config->'claiming') IS DISTINCT FROM 'boolean'
    THEN RAISE EXCEPTION 'Product queue configuration unavailable.'; END IF;
    FOREACH field IN ARRAY ARRAY['revision','maximum_nonterminal','maximum_progress',
        'accepted_per_minute','accepted_per_owner_minute','wait_seconds',
        'lease_seconds','recovery_batch']
    LOOP
        IF jsonb_typeof(p_config->field) IS DISTINCT FROM 'number'
           OR COALESCE(p_config->>field,'') !~ '^[1-9][0-9]{0,9}$'
           OR (p_config->>field)::bigint>2147483647
        THEN RAISE EXCEPTION 'Product queue bound unavailable.'; END IF;
    END LOOP;
    IF (p_config->>'revision')::integer<>p_expected+1
    THEN RAISE EXCEPTION 'Product queue revision differs.'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO current FROM gmi.product_queue_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO prior FROM gmi.product_job_events WHERE event_id=p_request;
    IF FOUND THEN
        IF prior.action<>'configured' OR prior.revision<>p_expected+1
           OR prior.control_receipt IS DISTINCT FROM p_config
        THEN RAISE EXCEPTION 'Product queue configuration replay differs.'; END IF;
        RETURN prior.control_receipt;
    END IF;
    IF current.singleton IS NULL OR current.revision<>p_expected
    THEN RAISE EXCEPTION 'Product queue configuration is stale.'; END IF;
    IF (p_config->>'maximum_nonterminal')::integer <
        (SELECT count(*) FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR (p_config->>'maximum_progress')::integer <
        (SELECT count(*) FROM gmi.product_jobs WHERE state='processing')
    THEN RAISE EXCEPTION 'Product queue bounds are below existing work.'; END IF;
    UPDATE gmi.product_queue_control SET
        revision=(p_config->>'revision')::integer,
        accepting=(p_config->>'accepting')::boolean,
        claiming=(p_config->>'claiming')::boolean,
        maximum_nonterminal=(p_config->>'maximum_nonterminal')::integer,
        maximum_progress=(p_config->>'maximum_progress')::integer,
        accepted_per_minute=(p_config->>'accepted_per_minute')::integer,
        accepted_per_owner_minute=(p_config->>'accepted_per_owner_minute')::integer,
        wait_seconds=(p_config->>'wait_seconds')::integer,
        lease_seconds=(p_config->>'lease_seconds')::integer,
        recovery_batch=(p_config->>'recovery_batch')::integer
        WHERE singleton=1 RETURNING * INTO configured;
    result:=to_jsonb(configured)-'singleton';
    IF result IS DISTINCT FROM p_config
    THEN RAISE EXCEPTION 'Product queue configuration readback differs.'; END IF;
    INSERT INTO gmi.product_job_events(event_id,revision,occurred_at,action,reason,control_receipt)
        VALUES(p_request,configured.revision,clock_timestamp(),'configured','revision',result);
    RETURN result;
END;
$configure_queue_control$;
""".replace("__GUARD__", _GUARD)
