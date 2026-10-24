"""Inactive C scheduling identity and native shared-queue admission.

Only waiting/ready/cancellation are introduced here. The future C fee/dispatch
owner must separately adopt execution, settlement and running recovery.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed candidate DDL. Historical definitions and production catalogs stay intact.
# ruff: noqa: E501
CONSTRAINTS = ("daily_product_operations_kind_check", "model_queue_kind_check")
DDL = """
ALTER TABLE gmi.daily_product_operations DROP CONSTRAINT daily_product_operations_kind_check;
ALTER TABLE gmi.daily_product_operations ADD CONSTRAINT daily_product_operations_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
ALTER TABLE gmi.model_queue DROP CONSTRAINT model_queue_kind_check;
ALTER TABLE gmi.model_queue ADD CONSTRAINT model_queue_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
"""
SIGNATURE = "bind_news_product_operation(uuid,uuid,text,uuid,boolean)"
BIND = """
CREATE FUNCTION gmi.bind_news_product_operation(
    p_owner uuid,p_attempt uuid,p_request text,p_operation uuid,p_bind boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_operation$
DECLARE linked gmi.daily_product_operations%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_request IS NULL OR p_operation IS NULL OR p_bind IS NULL
       OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
       OR p_request !~ '^[0-9a-f]{64}$'
       OR gmi.require_product_job_model_phase(p_owner,p_attempt,'news') IS DISTINCT FROM true
       OR NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs
            WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND request_sha256=p_request)
    THEN RAISE EXCEPTION 'News operation request unavailable.'; END IF;
    SELECT * INTO linked FROM gmi.daily_product_operations WHERE kind='news' AND operation_id=p_operation;
    IF NOT p_bind THEN
        IF linked.owner_user_id IS DISTINCT FROM p_owner OR linked.attempt_id IS DISTINCT FROM p_attempt
        THEN RAISE EXCEPTION 'News operation binding unavailable.'; END IF;
        IF EXISTS(SELECT 1 FROM gmi.news_model_operations WHERE owner_user_id=p_owner
            AND attempt_id=p_attempt AND operation_id=p_operation) THEN
            PERFORM gmi.read_running_news_model_input(p_owner,p_attempt);
        ELSE
            PERFORM gmi.require_news_model_input(p_owner,p_attempt,300);
        END IF;
        RETURN true;
    END IF;
    IF linked.operation_id IS NOT NULL OR EXISTS(SELECT 1 FROM gmi.daily_product_operations
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND kind='news')
    THEN RAISE EXCEPTION 'News operation is already bound.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_queue WHERE kind='news' AND operation_id=p_operation)
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE kind='news' AND operation_id=p_operation)
    THEN RAISE EXCEPTION 'News operation has prior activity.'; END IF;
    PERFORM gmi.require_news_model_input(p_owner,p_attempt,630);
    INSERT INTO gmi.daily_product_operations(owner_user_id,attempt_id,kind,operation_id)
        VALUES(p_owner,p_attempt,'news',p_operation);
    RETURN true;
END;
$news_operation$;
"""


def bind(previous: str) -> str:
    value = replace_once(
        previous,
        "    charge jsonb; wanted text[]; preceding boolean:=true; selected integer:=0;",
        "    charge jsonb; wanted text[]; preceding boolean:=true; selected integer:=0; news_absent boolean:=false;",
    )
    value = replace_once(
        value,
        "\nBEGIN\n",
        """
BEGIN
    IF p_kind='news' THEN
        RETURN gmi.bind_news_product_operation(p_owner,p_attempt,p_request,p_operation,p_bind);
    END IF;
""",
    )
    value = replace_once(
        value,
        "    wanted:=CASE p_kind WHEN 'research' THEN ARRAY['extraction','synthesis']",
        """    IF p_kind='translation' AND attempt.state#>>'{execution_budget,version}'='automatic-product-v4'
       AND jsonb_typeof(attempt.state->'news_absence')='object' THEN
        -- An independently sealed empty C source phase is not failed research.
        -- Do not infer absence from a stage label or release uncertain charges.
        SELECT gmi.product_job_news_reference(j,clock_timestamp())->>'kind'='news_absence'
            INTO news_absent FROM gmi.product_jobs j
            WHERE j.owner_user_id=p_owner AND j.request_id=p_attempt;
    END IF;
    wanted:=CASE p_kind WHEN 'research' THEN ARRAY['extraction','synthesis']""",
    )
    return replace_once(
        value,
        "        ELSIF selected=0 AND charge->>'state' IS DISTINCT FROM 'settled' THEN",
        """        ELSIF selected=0 AND charge->>'state' IS DISTINCT FROM 'settled'
            AND NOT(COALESCE(news_absent,false) AND charge->>'stage' IN('news_research','news_review')
                AND charge->>'state'='no_evidence') THEN""",
    )


def operation(previous: str) -> str:
    result = replace_once(
        previous,
        "p_kind NOT IN('research','translation','strategy')",
        "p_kind NOT IN('research','translation','strategy','news')",
    )
    result = replace_once(
        result,
        "    IF linked.operation_id IS NULL THEN\n",
        """    IF linked.operation_id IS NULL THEN
        IF p_kind='news' THEN RAISE EXCEPTION 'News requires a bound product operation.'; END IF;
""",
    )
    return replace_once(
        result,
        "    IF p_fresh THEN\n",
        """    IF p_fresh THEN
        IF p_kind='news' THEN
            PERFORM gmi.require_news_model_input(p_owner,linked.attempt_id,300);
        END IF;
""",
    )


def fenced(previous: str) -> str:
    return replace_once(
        previous,
        """        ELSE
            SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
""",
        """        ELSIF link.kind='news' THEN
            -- This candidate admits waiting/ready only. The independent C fee
            -- owner must replace this branch before dispatch can be installed.
            -- An unexpected execution remains rejected by the missing-fee gate.
            item:=NULL;
        ELSE
            SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
""",
    )


def queue(previous: str) -> str:
    result = replace_once(
        previous,
        "p_kind NOT IN ('research','translation','strategy')",
        "p_kind NOT IN ('research','translation','strategy','news')",
    )
    return replace_once(
        result,
        "    PERFORM gmi.password_policy_lock();\n",
        """    IF p_kind='news' AND p_action='enter' THEN
        PERFORM gmi.require_news_model_input(p_owner,
            (SELECT attempt_id FROM gmi.daily_product_operations
                WHERE owner_user_id=p_owner AND kind='news' AND operation_id=p_operation),630);
    END IF;
    PERFORM gmi.password_policy_lock();
""",
    )
