"""Undispatched C reservation closure and shared queue/risk integration.

No dispatched operation can use this zero-usage release. The later dispatch
owner must extend the lifecycle before exposing any C model execution.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed candidate SQL; current catalogs and grants are not changed on import.
# ruff: noqa: E501
CLOSE_SIGNATURE = "close_undispatched_news_models(uuid,uuid,text)"
CLOSE = """
CREATE FUNCTION gmi.close_undispatched_news_models(p_owner uuid,p_operation uuid,p_binding_sha256 text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_model_close$
DECLARE item gmi.news_model_operations%ROWTYPE; refund bigint;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding_sha256 IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News fee closure unavailable.'; END IF;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    SELECT * INTO item FROM gmi.news_model_operations
        WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    IF item.operation_id IS NULL OR item.binding_sha256 IS DISTINCT FROM p_binding_sha256
       OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
    THEN RAISE EXCEPTION 'News fee closure binding unavailable.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_executions WHERE operation_id=p_operation)
    THEN RAISE EXCEPTION 'News fee closure cannot infer undispatched usage.'; END IF;
    IF item.closed THEN RETURN false; END IF;
    IF item.extraction_state<>'reserved' OR item.synthesis_state<>'reserved' OR item.slot_released
    THEN RAISE EXCEPTION 'News fee closure state unavailable.'; END IF;
    refund:=item.extraction_reserved+item.synthesis_reserved;
    UPDATE gmi.news_model_operations SET extraction_state='released',synthesis_state='released',
        closed=true,slot_released=true,closed_at=greatest(clock_timestamp(),created_at)
        WHERE operation_id=p_operation;
    UPDATE gmi.research_cost_control SET held_units=held_units-refund,active_count=active_count-1
        WHERE singleton=1 AND held_units>=refund AND active_count>=1;
    IF NOT FOUND THEN RAISE EXCEPTION 'News fee global closure unavailable.'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units-refund,active_count=active_count-1
        WHERE owner_user_id=p_owner AND held_units>=refund AND active_count>=1;
    IF NOT FOUND THEN RAISE EXCEPTION 'News fee owner closure unavailable.'; END IF;
    RETURN true;
END;
$news_model_close$;
"""


def risk(previous: str) -> str:
    return replace_once(
        previous,
        "        WHEN 'research_cost_operations' THEN (item->>'extraction_reserved')::bigint+",
        """        WHEN 'news_model_operations' THEN (item->>'extraction_reserved')::bigint+
            (item->>'synthesis_reserved')::bigint
        WHEN 'research_cost_operations' THEN (item->>'extraction_reserved')::bigint+""",
    )


def queue(previous: str) -> str:
    value = replace_once(
        previous,
        "        WHEN 'report_translation_attempts' THEN 'translation' ELSE 'strategy' END;",
        "        WHEN 'report_translation_attempts' THEN 'translation' WHEN 'news_model_operations' THEN 'news' ELSE 'strategy' END;",
    )
    return replace_once(
        value,
        "    ELSIF ticket.operation_id IS NOT NULL THEN\n",
        """        IF selected_kind='news' THEN
            -- The model/closure clock was fixed before reservation. Queue
            -- acquisition may not start another 300-second execution window.
            UPDATE gmi.model_queue SET deadline=(item->>'deadline_at')::timestamptz+interval '30 seconds'
                WHERE kind=selected_kind AND operation_id=identifier;
        END IF;
    ELSIF ticket.operation_id IS NOT NULL THEN
""",
    )


def fenced(previous: str) -> str:
    return replace_once(
        previous,
        """            -- This candidate admits waiting/ready only. The independent C fee
            -- owner must replace this branch before dispatch can be installed.
            -- An unexpected execution remains rejected by the missing-fee gate.
            item:=NULL;""",
        """            SELECT to_jsonb(t) INTO item FROM gmi.news_model_operations t
                WHERE operation_id=link.operation_id;""",
    )


def reap(previous: str) -> str:
    value = replace_once(
        previous,
        """            ELSE
                SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
""",
        """            ELSIF ticket.kind='news' THEN
                SELECT to_jsonb(t) INTO item FROM gmi.news_model_operations t
                    WHERE operation_id=ticket.operation_id FOR UPDATE;
                stages:=ARRAY['extraction','synthesis'];
                IF EXISTS(SELECT 1 FROM gmi.model_executions WHERE operation_id=ticket.operation_id)
                   OR item->>'extraction_state' IS DISTINCT FROM 'reserved'
                   OR item->>'synthesis_state' IS DISTINCT FROM 'reserved'
                THEN RAISE EXCEPTION 'News expiry cannot infer undispatched usage.'; END IF;
            ELSE
                SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
""",
    )
    return replace_once(
        value,
        """            ELSE
                UPDATE gmi.strategy_attempts SET slot_released=true,updated_at=stamp,
""",
        """            ELSIF ticket.kind='news' THEN
                UPDATE gmi.news_model_operations SET slot_released=true,closed=true,closed_at=stamp,
                    extraction_state='released',synthesis_state='released' WHERE operation_id=ticket.operation_id;
            ELSE
                UPDATE gmi.strategy_attempts SET slot_released=true,updated_at=stamp,
""",
    )
