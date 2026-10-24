"""Inactive C strategy publication bound to independently sealed news custody.

These exact successor transforms preserve A/B admission and settlement. The
candidate verifier installs them only inside its isolated rollback transaction.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Frozen predecessor fragments, never caller-selected SQL.
# ruff: noqa: E501

COMMAND_SIGNATURE = (
    "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)"
)


def competition(previous: str) -> str:
    value = replace_once(
        previous,
        "WHEN p_plan->>'version'='strategic-plan-v3' "
        "THEN 'saved_strategic_research_v3' ELSE 'saved_strategic_research_v2' END)",
        "WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v4' "
        "THEN 'saved_strategic_research_v4' WHEN p_plan->>'version'='strategic-plan-v3' "
        "THEN 'saved_strategic_research_v3' ELSE 'saved_strategic_research_v2' END)",
    )
    return replace_once(
        value,
        "OR document#>'{artifact,bundle}' IS DISTINCT FROM convert_from(saved,'UTF8')::jsonb",
        "OR (CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v4' "
        "THEN document#>'{artifact,bundle,base}' ELSE document#>'{artifact,bundle}' END) "
        "IS DISTINCT FROM convert_from(saved,'UTF8')::jsonb",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "    publication_bundle jsonb;\n",
        "    publication_bundle jsonb;\n"
        "    news_job gmi.product_jobs%ROWTYPE; news_saved gmi.saved_news_outcomes%ROWTYPE;\n"
        "    news_value jsonb; news_reference jsonb; news_binding text;\n",
    )
    value = replace_once(
        value,
        "    stamp:=clock_timestamp();\n    IF p_action='reserve' THEN",
        """    IF p_action IN ('reserve','dispatch','complete') THEN
        SELECT j.* INTO news_job FROM gmi.daily_product_operations operation
            JOIN gmi.daily_product_attempts attempt
                ON attempt.owner_user_id=operation.owner_user_id AND attempt.attempt_id=operation.attempt_id
            JOIN gmi.product_jobs j
                ON j.owner_user_id=attempt.owner_user_id AND j.request_id=attempt.attempt_id
            WHERE operation.owner_user_id=p_owner AND operation.operation_id=p_run AND operation.kind='strategy'
                AND attempt.state#>>'{execution_budget,version}'='automatic-product-v4';
        IF news_job.request_id IS NOT NULL THEN
            -- Current worker/fence/phase/session and the saved independent C
            -- reference are both required. Embedded caller bytes grant nothing.
            PERFORM gmi.require_product_job_model_phase(p_owner,news_job.request_id,'strategy');
            news_reference:=gmi.product_job_news_reference(news_job,clock_timestamp());
            SELECT * INTO news_saved FROM gmi.saved_news_outcomes
                WHERE owner_user_id=p_owner AND attempt_id=news_job.request_id;
            news_value:=convert_from(news_saved.content,'UTF8')::jsonb;
            -- Without B, strategy uses the saved target binding while C seals
            -- its deterministic empty candidate boundary. Rebuild that boundary
            -- from independent original custody, never from the supplied news.
            SELECT encode(sha256(gmi.news_binding_canonical(
                original_custody.binding||jsonb_build_object('phase','candidates',
                    'parent_sha256',original_custody.sha256),0)),'hex')
                INTO news_binding FROM gmi.automatic_strategy_originals original_custody
                WHERE original_custody.owner_user_id=p_owner AND original_custody.run_id=p_run
                    AND original_custody.attempt_id=news_job.request_id AND original_custody.sha256=p_binding;
            news_binding:=COALESCE(news_binding,p_binding);
            IF news_saved.report_id IS DISTINCT FROM p_report
               OR news_saved.sha256 IS DISTINCT FROM news_reference->>'content_sha256'
               OR news_value->>'owner_user_id' IS DISTINCT FROM p_owner::text
               OR news_value->>'attempt_id' IS DISTINCT FROM news_job.request_id::text
               OR news_value->>'request_sha256' IS DISTINCT FROM news_job.request_sha256
               OR news_value#>>'{binding,collection_binding_sha256}' IS DISTINCT FROM news_binding
               OR p_plan->>'version' IS DISTINCT FROM 'strategic-plan-v3'
            THEN RAISE EXCEPTION 'Strategic news custody differs.'; END IF;
            IF p_action='complete' THEN
                IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
                THEN RAISE EXCEPTION 'Strategic news publication bytes unavailable.'; END IF;
                document:=convert_from(p_payload,'UTF8')::jsonb;
                IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v4'
                   OR document#>>'{artifact,bundle,schema_version}' IS DISTINCT FROM 'strategy_evidence_v4'
                   OR document#>'{artifact,bundle,news}' IS DISTINCT FROM news_value
                THEN RAISE EXCEPTION 'Strategic news publication differs from custody.'; END IF;
            END IF;
        END IF;
    END IF;
    stamp:=clock_timestamp();
    IF p_action='reserve' THEN""",
    )
    value = replace_once(
        value,
        "document->>'schema_version' IS DISTINCT FROM (CASE\n"
        "                WHEN p_plan->>'version'='strategic-plan-v3' THEN 'saved_strategic_research_v3'\n",
        "document->>'schema_version' IS DISTINCT FROM (CASE\n"
        "                WHEN news_value IS NOT NULL THEN 'saved_strategic_research_v4'\n"
        "                WHEN p_plan->>'version'='strategic-plan-v3' THEN 'saved_strategic_research_v3'\n",
    )
    return replace_once(
        value,
        """            publication_bundle:=CASE WHEN competition
                THEN document#>'{artifact,bundle,base}'
                ELSE document#>'{artifact,bundle}' END;""",
        """            publication_bundle:=CASE WHEN news_value IS NOT NULL
                THEN document#>'{artifact,bundle,base}' ELSE document#>'{artifact,bundle}' END;
            IF competition THEN publication_bundle:=publication_bundle->'base'; END IF;""",
    )


def original(previous: str) -> str:
    value = replace_once(
        previous,
        "DECLARE item gmi.automatic_strategy_originals%ROWTYPE; document jsonb; expected jsonb;",
        "DECLARE item gmi.automatic_strategy_originals%ROWTYPE; document jsonb; expected jsonb;\n"
        "    plan jsonb; bundle jsonb;",
    )
    value = replace_once(
        value,
        "        document:=convert_from(p_payload,'UTF8')::jsonb;",
        """        document:=convert_from(p_payload,'UTF8')::jsonb;
        SELECT execution.plan INTO plan FROM gmi.automatic_research_plans execution
            WHERE execution.owner_user_id=p_owner AND execution.attempt_id=item.attempt_id;
        bundle:=CASE WHEN plan->>'version'='automatic-research-plan-v5'
            THEN document#>'{artifact,bundle,base}' ELSE document#>'{artifact,bundle}' END;""",
    )
    value = replace_once(
        value,
        "document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v1'",
        "document->>'schema_version' IS DISTINCT FROM (CASE "
        "WHEN plan->>'version'='automatic-research-plan-v5' THEN 'saved_strategic_research_v4' "
        "WHEN plan#>>'{model_plan,version}'='strategic-plan-v3' THEN 'saved_strategic_research_v3' "
        "ELSE 'saved_strategic_research_v1' END)",
    )
    return replace_once(
        value,
        "encode(sha256(convert_to((document#>'{artifact,bundle}')::text,'UTF8')),'hex')",
        "encode(sha256(convert_to(bundle::text,'UTF8')),'hex')",
    )
