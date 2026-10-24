"""Inactive C model receipts and terminal release reuse the existing owners."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Explicit candidate constraints; historical migrations remain byte-identical.
# ruff: noqa: E501
CONSTRAINTS = (
    "model_executions_kind_check",
    "model_execution_releases_kind_check",
    "model_risk_isolations_kind_check",
)
DDL = """
ALTER TABLE gmi.model_executions DROP CONSTRAINT model_executions_kind_check;
ALTER TABLE gmi.model_executions ADD CONSTRAINT model_executions_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
ALTER TABLE gmi.model_execution_releases DROP CONSTRAINT model_execution_releases_kind_check;
ALTER TABLE gmi.model_execution_releases ADD CONSTRAINT model_execution_releases_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
ALTER TABLE gmi.model_risk_isolations DROP CONSTRAINT model_risk_isolations_kind_check;
ALTER TABLE gmi.model_risk_isolations ADD CONSTRAINT model_risk_isolations_kind_check
    CHECK(kind IN('research','translation','strategy','news'));
"""


def item(previous: str) -> str:
    return replace_once(
        previous,
        """    ELSIF p_kind='translation' THEN
        SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
        """    ELSIF p_kind='news' THEN
        SELECT to_jsonb(t) INTO item FROM gmi.news_model_operations t
            WHERE operation_id=p_operation AND owner_user_id=p_owner FOR UPDATE;
    ELSIF p_kind='translation' THEN
        SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t""",
    )


def record(previous: str) -> str:
    return replace_once(
        replace_once(
            previous,
            "WHEN p_kind='research' AND p_stage IN ('extraction','synthesis')",
            "WHEN p_kind IN('research','news') AND p_stage IN ('extraction','synthesis')",
        ),
        "(p_kind='research' AND item->>'closed' IS DISTINCT FROM 'false')",
        "(p_kind IN('research','news') AND item->>'closed' IS DISTINCT FROM 'false')",
    )


def release(previous: str) -> str:
    value = replace_once(
        previous,
        """    IF p_kind='research' THEN
        IF item->>'closed' IS DISTINCT FROM 'true' THEN RETURN false; END IF;""",
        """    IF p_kind IN('research','news') THEN
        IF item->>'closed' IS DISTINCT FROM 'true' THEN RETURN false; END IF;""",
    )
    value = replace_once(
        value,
        "WHEN p_kind='research' THEN item->>(selected_stage || '_state')",
        "WHEN p_kind IN('research','news') THEN item->>(selected_stage || '_state')",
    )
    value = replace_once(
        value,
        "WHEN p_kind='research' THEN (item->>(selected_stage || '_reserved'))::bigint",
        "WHEN p_kind IN('research','news') THEN (item->>(selected_stage || '_reserved'))::bigint",
    )
    return replace_once(
        value,
        """    ELSIF p_kind='translation' THEN
        UPDATE gmi.report_translation_attempts SET slot_released=true""",
        """    ELSIF p_kind='news' THEN
        UPDATE gmi.news_model_operations SET slot_released=true
            WHERE operation_id=p_operation;
    ELSIF p_kind='translation' THEN
        UPDATE gmi.report_translation_attempts SET slot_released=true""",
    )


def completion(previous: str) -> str:
    value = replace_once(
        previous,
        "p_kind NOT IN ('research','translation','strategy')",
        "p_kind NOT IN ('research','translation','strategy','news')",
    )
    value = replace_once(
        value,
        "jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND 5",
        "jsonb_array_length(attempt.state->'stages') NOT BETWEEN 1 AND (CASE WHEN attempt.state#>>'{execution_budget,version}'='automatic-product-v4' THEN 7 ELSE 5 END)",
    )
    value = replace_once(
        value,
        "WHEN p_kind='research' THEN item->>(p_stage || '_state')",
        "WHEN p_kind IN('research','news') THEN item->>(p_stage || '_state')",
    )
    return replace_once(
        value,
        "WHEN p_kind='research' THEN (item->>(p_stage || '_spent'))::bigint",
        "WHEN p_kind IN('research','news') THEN (item->>(p_stage || '_spent'))::bigint",
    )


def reap(previous: str) -> str:
    value = replace_once(
        previous,
        """                IF EXISTS(SELECT 1 FROM gmi.model_executions WHERE operation_id=ticket.operation_id)
                   OR item->>'extraction_state' IS DISTINCT FROM 'reserved'
                   OR item->>'synthesis_state' IS DISTINCT FROM 'reserved'
                THEN RAISE EXCEPTION 'News expiry cannot infer undispatched usage.'; END IF;""",
        """                IF EXISTS(SELECT 1 FROM gmi.model_executions e WHERE e.operation_id=ticket.operation_id
                    AND (e.kind<>'news' OR e.owner_user_id<>ticket.owner_user_id
                        OR e.stage NOT IN('extraction','synthesis') OR item->>(e.stage || '_state')='reserved'))
                   OR EXISTS(SELECT 1 FROM unnest(stages) s WHERE item->>(s || '_state') IN('dispatched','settled')
                        AND NOT EXISTS(SELECT 1 FROM gmi.model_executions e WHERE e.kind='news'
                            AND e.operation_id=ticket.operation_id AND e.stage=s AND e.owner_user_id=ticket.owner_user_id))
                THEN RAISE EXCEPTION 'News expiry cannot infer undispatched usage.'; END IF;""",
    )
    return replace_once(
        value,
        """                    extraction_state='released',synthesis_state='released' WHERE operation_id=ticket.operation_id;""",
        """                    extraction_state=CASE extraction_state WHEN 'reserved' THEN 'released' ELSE extraction_state END,
                    synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released' ELSE synthesis_state END
                    WHERE operation_id=ticket.operation_id;""",
    )
