"""B-only immutable deadlines installed by the SC32 successor migration.

Production adoption is separate from preparing these definitions. Historical
products keep thirty minutes. A budget is accepted only on INSERT against the owner's
enabled finite source catalog; later revocation cannot rewrite retained timing.
"""
# Reviewed PostgreSQL literals.
# ruff: noqa: E501

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

DEADLINE_SIGNATURE = "daily_product_deadline(jsonb)"
GUARD_SIGNATURE = "competition_product_budget_guard()"

DEADLINE = """
CREATE FUNCTION gmi.daily_product_deadline(p_state jsonb)
RETURNS timestamptz LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $product_deadline$
DECLARE budget jsonb; profiles integer; histories integer; seconds integer; names jsonb;
    created timestamptz;
BEGIN
    created:=(p_state->>'created_at')::timestamptz;
    IF created IS NULL OR NOT isfinite(created)
    THEN RAISE EXCEPTION 'Product creation unavailable.'; END IF;
    budget:=p_state->'execution_budget';
    IF budget IS NULL OR budget='null'::jsonb
    THEN RETURN created+interval '30 minutes'; END IF;
    IF jsonb_typeof(budget) IS DISTINCT FROM 'object'
       OR budget-ARRAY['version','authority_revision','profiles','histories']<>'{}'::jsonb
       OR budget->>'version' IS DISTINCT FROM 'competition-product-v1'
       OR jsonb_typeof(budget->'authority_revision') IS DISTINCT FROM 'number'
       OR COALESCE(budget->>'authority_revision','') !~ '^[1-9][0-9]{0,9}$'
       OR (budget->>'authority_revision')::bigint>2147483647
       OR jsonb_typeof(budget->'profiles') IS DISTINCT FROM 'number'
       OR COALESCE(budget->>'profiles','') !~ '^[0-6]$'
       OR jsonb_typeof(budget->'histories') IS DISTINCT FROM 'number'
       OR COALESCE(budget->>'histories','') !~ '^[0-6]$'
    THEN RAISE EXCEPTION 'Product execution budget unavailable.'; END IF;
    profiles:=(budget->>'profiles')::integer;
    histories:=(budget->>'histories')::integer;
    IF profiles+histories=0
    THEN RAISE EXCEPTION 'Product source inventory unavailable.'; END IF;
    SELECT jsonb_agg(value->'stage' ORDER BY ord) INTO names
        FROM jsonb_array_elements(p_state->'stages') WITH ORDINALITY AS stage(value,ord);
    IF p_state->>'kind'='report' AND names IN (
        '["extraction","synthesis","strategic_synthesis","strategic_review"]'::jsonb,
        '["extraction","synthesis","strategic_synthesis","strategic_review","language"]'::jsonb)
    THEN seconds:=profiles*114+histories*102+1830;
    ELSIF p_state->>'kind'='strategy'
        AND names='["strategic_synthesis","strategic_review"]'::jsonb
    THEN seconds:=profiles*114+histories*102+570;
    ELSE RAISE EXCEPTION 'Product strategic stage plan unavailable.'; END IF;
    RETURN created+make_interval(secs=>((seconds+59)/60)*60);
END;
$product_deadline$;
"""

GUARD = """
CREATE FUNCTION gmi.competition_product_budget_guard()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $product_budget_guard$
DECLARE budget jsonb; catalog gmi.competition_collection_control_events%ROWTYPE;
    end_at timestamptz; session_end timestamptz; stamp timestamptz; source_use jsonb;
BEGIN
    budget:=COALESCE(NEW.state->'execution_budget','null'::jsonb);
    IF TG_OP='UPDATE' THEN
        IF budget IS DISTINCT FROM COALESCE(OLD.state->'execution_budget','null'::jsonb)
        THEN RAISE EXCEPTION 'Product execution budget is immutable.'; END IF;
        RETURN NEW;
    END IF;
    IF budget='null'::jsonb THEN RETURN NEW; END IF;
    end_at:=gmi.daily_product_deadline(NEW.state);
    IF gmi.lock_daily_product_execution(NEW.owner_user_id) IS DISTINCT FROM true
       OR gmi.password_business_guard(NEW.owner_user_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Product budget identity unavailable.'; END IF;
    SELECT * INTO catalog FROM gmi.competition_collection_control_events
        WHERE owner_user_id=NEW.owner_user_id
            AND revision=(budget->>'authority_revision')::bigint;
    IF catalog.owner_user_id IS NULL OR NOT catalog.enabled
       OR catalog.plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v2'
       OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
            WHERE owner_user_id=NEW.owner_user_id AND enabled AND plan=catalog.plan
                AND revision=catalog.revision AND receipts=catalog.receipts)
       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
            WHERE owner_user_id=NEW.owner_user_id AND enabled AND plan=catalog.plan->'model_plan')
       OR jsonb_array_length(catalog.plan->'profiles')<>(budget->>'profiles')::integer
       OR jsonb_array_length(catalog.plan->'histories')<>(budget->>'histories')::integer
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages')
            WHERE value->>'stage' IN ('strategic_synthesis','strategic_review')
                AND value->'cost_policy' IS DISTINCT FROM catalog.plan#>'{model_plan,cost}')
    THEN RAISE EXCEPTION 'Product source catalog differs.'; END IF;
    PERFORM gmi.validate_competition_plan(catalog.plan);
    stamp:=clock_timestamp();
    SELECT least(idle_expires_at,absolute_expires_at) INTO session_end
        FROM gmi.application_sessions
        WHERE user_id=NEW.owner_user_id AND revoked_at IS NULL
            AND session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    IF NEW.created_at>stamp OR end_at<=stamp OR session_end IS NULL OR session_end<end_at
       OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz IS NULL
       OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<end_at
       OR (catalog.plan#>>'{model_plan,expires_at}')::timestamptz<=end_at
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(catalog.plan#>'{model_plan,source_grants}')
            WHERE (value->>'expires_at')::timestamptz<=end_at)
    THEN RAISE EXCEPTION 'Product budget remaining time unavailable.'; END IF;
    FOR source_use IN SELECT value FROM jsonb_array_elements(catalog.plan->'profiles')
        UNION ALL SELECT value->'use' FROM jsonb_array_elements(catalog.plan->'histories') LOOP
        IF (source_use->>'expires_at')::timestamptz<=end_at
        THEN RAISE EXCEPTION 'Product source expires before completion.'; END IF;
    END LOOP;
    RETURN NEW;
END;
$product_budget_guard$;
"""

TRIGGER = """
CREATE TRIGGER competition_product_budget_guard
    BEFORE INSERT OR UPDATE ON gmi.daily_product_attempts
    FOR EACH ROW EXECUTE FUNCTION gmi.competition_product_budget_guard();
"""


def operation_body(previous: str) -> str:
    return replace_once(
        previous,
        "attempt.created_at+interval '30 minutes'",
        "gmi.daily_product_deadline(attempt.state)",
    )


def reap_body(previous: str) -> str:
    return replace_once(
        previous,
        "a.created_at+interval '30 minutes'",
        "gmi.daily_product_deadline(a.state)",
    )


def next_deadlines_body(previous: str) -> str:
    old = "a.created_at+interval '30 minutes'"
    if previous.count(old) != 3:
        raise ValueError("Product maintenance deadline predecessor differs.")
    return previous.replace(old, "gmi.daily_product_deadline(a.state)")


def registration_body(previous: str) -> str:
    value = replace_once(
        previous,
        "parent.created_at+interval '30 minutes'",
        "gmi.daily_product_deadline(parent.state)",
    )
    return replace_once(
        value,
        "    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='strategy' AND operation_id=p_run)",
        """    IF COALESCE(parent.state->'execution_budget','null'::jsonb)<>'null'::jsonb
       AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control_events
            WHERE owner_user_id=p_owner AND enabled AND plan=p_plan
                AND revision=(parent.state#>>'{execution_budget,authority_revision}')::bigint)
    THEN RAISE EXCEPTION 'Collection product catalog differs.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='strategy' AND operation_id=p_run)""",
    )
