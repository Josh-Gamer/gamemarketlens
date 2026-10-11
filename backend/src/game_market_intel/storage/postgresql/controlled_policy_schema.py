"""Audited activation/restore of the approved daily and manual-review policies.

This is an operator maintenance boundary, never an administration browser API.
Daily limits and the product cooldown share their existing version selector.
No fee, product, session, execution or recovery-attempt record is rewritten.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# SQL definitions are frozen by successor catalog admission.
# ruff: noqa: E501
TABLES = ("controlled_policy_control", "controlled_policy_changes")
SIGNATURE = (
    "configure_controlled_policies(uuid,integer,text,boolean,boolean,boolean,text)"
)
READ_SIGNATURE = "read_controlled_policy_state()"
DDL = """
CREATE TABLE gmi.controlled_policy_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    revision integer NOT NULL CHECK(revision>=0)
);
INSERT INTO gmi.controlled_policy_control VALUES(1,0);
CREATE TABLE gmi.controlled_policy_changes (
    request_id uuid PRIMARY KEY CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    revision integer UNIQUE NOT NULL CHECK(revision>0),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    request jsonb NOT NULL CHECK(jsonb_typeof(request)='object' AND octet_length(request::text)<=2048),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at))
);
"""

GUARD = replace_once(
    replace_once(
        OPERATOR_GUARD,
        "Model cost calibration unavailable.",
        "Controlled policy configuration unavailable.",
    ),
    "Model cost calibration request unavailable.",
    "Controlled policy request unavailable.",
)
READ_GUARD = replace_once(
    GUARD,
    "    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid\n"
    "    THEN RAISE EXCEPTION 'Controlled policy request unavailable.'; END IF;\n",
    "",
)

READ = replace_once(
    """
CREATE FUNCTION gmi.read_controlled_policy_state() RETURNS jsonb
LANGUAGE plpgsql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $controlled_read$
DECLARE result jsonb;
BEGIN
__GUARD__
    SELECT jsonb_build_object('revision',c.revision,
        'daily_version',d.active_version,'daily_limits',p.limits,
        'manual_enabled',m.enabled,'manual_version',m.version,
        'automatic_enabled',a.enabled)
    INTO result FROM gmi.controlled_policy_control c
        JOIN gmi.daily_product_control d USING(singleton)
        JOIN gmi.administration_recovery_control m USING(singleton)
        JOIN gmi.model_recovery_control a USING(singleton)
        LEFT JOIN gmi.daily_product_policies p ON p.version=d.active_version
        WHERE c.singleton=1;
    IF result IS NULL THEN RAISE EXCEPTION 'Controlled policy state unavailable.'; END IF;
    RETURN result;
END $controlled_read$;
""",
    "__GUARD__",
    READ_GUARD,
)

CONFIGURE = replace_once(
    """
CREATE FUNCTION gmi.configure_controlled_policies(
    p_request uuid,p_revision integer,p_expected_daily text,p_expected_manual boolean,
    p_daily_enabled boolean,p_manual_enabled boolean,p_reason text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $controlled_policies$
DECLARE prior gmi.controlled_policy_changes%ROWTYPE; request_value jsonb;
    active text; manual boolean; policy_revision integer; actor_hash text;
    next_version text; limits_value jsonb; result jsonb; stamp timestamptz;
BEGIN
__GUARD__
    IF p_revision IS NULL OR p_revision<0 OR p_revision>=2147483647
       OR p_expected_manual IS NULL OR p_daily_enabled IS NULL OR p_manual_enabled IS NULL
       OR p_reason IS NULL OR p_reason NOT IN('activate','restore')
       OR (p_expected_daily IS NOT NULL AND p_expected_daily !~ '^[a-z0-9][a-z0-9_.-]{0,63}$')
    THEN RAISE EXCEPTION 'Controlled policy input invalid.'; END IF;
    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    request_value:=jsonb_build_object('expected_revision',p_revision,
        'expected_daily',p_expected_daily,'expected_manual',p_expected_manual,
        'daily_enabled',p_daily_enabled,'manual_enabled',p_manual_enabled,'reason',p_reason);
    -- Same password/config/global order as admission, recovery and settlement.
    -- No account/session lock and no external IO is taken under these locks.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Controlled policy accounting unavailable.'; END IF;
    SELECT revision INTO policy_revision FROM gmi.controlled_policy_control
        WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Controlled policy revision unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.controlled_policy_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.actor_sha256 IS DISTINCT FROM actor_hash OR prior.request IS DISTINCT FROM request_value
        THEN RAISE EXCEPTION 'Controlled policy request conflict.'; END IF;
        -- Replaying a committed receipt cannot reapply its old state.
        RETURN prior.receipt;
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.daily_product_policy_changes WHERE request_id=p_request)
    THEN RAISE EXCEPTION 'Controlled policy legacy request conflict.'; END IF;
    SELECT active_version INTO active FROM gmi.daily_product_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Daily product control unavailable.'; END IF;
    SELECT enabled INTO manual FROM gmi.administration_recovery_control
        WHERE singleton=1 AND version='manual-response-review-v1' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Manual review control unavailable.'; END IF;
    IF policy_revision<>p_revision OR active IS DISTINCT FROM p_expected_daily
       OR manual IS DISTINCT FROM p_expected_manual
    THEN RAISE EXCEPTION 'Controlled policy state changed.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN('waiting','running'))
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased')
       OR EXISTS(SELECT 1 FROM gmi.administration_recovery_requests r
           JOIN gmi.administration_recovery_checks c USING(request_id)
           WHERE c.result IS NULL AND (r.expires_at>clock_timestamp()
               OR c.expires_at>clock_timestamp()))
    THEN RAISE EXCEPTION 'Close and drain before controlled policy configuration.'; END IF;
    IF p_manual_enabled AND NOT EXISTS(
        SELECT 1 FROM gmi.model_recovery_control WHERE singleton=1 AND enabled)
    THEN RAISE EXCEPTION 'Automatic recovery must remain enabled.'; END IF;
    next_version:=CASE WHEN p_daily_enabled THEN 'public-five-stage-2026-10-10-v1' END;
    IF active IS NOT DISTINCT FROM next_version AND manual=p_manual_enabled
    THEN RAISE EXCEPTION 'Controlled policy state is unchanged.'; END IF;
    IF p_daily_enabled AND active IS DISTINCT FROM next_version THEN
        limits_value:=jsonb_build_object('version',next_version,'timezone','UTC',
            'successful_reports',5,'paid_attempts',8,'risk_units',10000000000::bigint);
        PERFORM gmi.configure_daily_product_policy(p_request,active,limits_value,
            CASE WHEN active IS NULL THEN 'initial' ELSE 'revision' END);
    ELSIF NOT p_daily_enabled THEN
        UPDATE gmi.daily_product_control SET active_version=NULL WHERE singleton=1;
    END IF;
    UPDATE gmi.administration_recovery_control SET enabled=p_manual_enabled WHERE singleton=1;
    UPDATE gmi.controlled_policy_control SET revision=revision+1 WHERE singleton=1;
    stamp:=clock_timestamp();
    result:=jsonb_build_object('request_id',p_request,'revision',policy_revision+1,
        'previous_daily',active,'daily_version',next_version,
        'previous_manual',manual,'manual_enabled',p_manual_enabled,
        'reason',p_reason,'actor_sha256',actor_hash,'occurred_at',stamp);
    INSERT INTO gmi.controlled_policy_changes VALUES(
        p_request,policy_revision+1,actor_hash,request_value,result,stamp);
    RETURN result;
END $controlled_policies$;
""",
    "__GUARD__",
    GUARD,
)
