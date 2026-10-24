"""Inactive paid-translation custody proof for a C phase checkpoint.

Saved partial presentations remain valid custody; canonical completion separately
checks missing reader units. Proven original language uses its own unused receipt.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL. No installer, runtime grants, fresh execution or retries.
# ruff: noqa: E501
SIGNATURE = (
    "product_job_translation_reference(gmi.product_jobs,timestamp with time zone)"
)
REFERENCE = """
CREATE FUNCTION gmi.product_job_translation_reference(j gmi.product_jobs,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_reference$
DECLARE model gmi.report_translation_attempts%ROWTYPE; saved gmi.report_translation_artifacts%ROWTYPE;
    execution gmi.automatic_research_plans%ROWTYPE; original gmi.automatic_report_artifacts%ROWTYPE;
    state jsonb; document jsonb; language_stage jsonb; language text; operation uuid;
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts a,
        LATERAL jsonb_array_elements(a.state->'stages') s
        WHERE a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id
            AND s->>'stage'='language' AND s->>'state'='native_language') THEN
        RETURN gmi.product_job_native_language_reference(j,p_at);
    END IF;
    IF j.kind IS DISTINCT FROM 'report' OR j.owner_user_id IS NULL OR j.request_id IS NULL
       OR j.execution_started_at IS NULL OR j.report_id IS NULL
       OR p_at IS NULL OR NOT isfinite(p_at)
       OR (SELECT count(*) FROM gmi.daily_product_operations
            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='translation')<>1
    THEN RAISE EXCEPTION 'Translation reference product binding unavailable.'; END IF;
    SELECT operation_id INTO operation FROM gmi.daily_product_operations
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND kind='translation';
    SELECT * INTO execution FROM gmi.automatic_research_plans
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a
        WHERE a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id;
    SELECT * INTO model FROM gmi.report_translation_attempts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=operation;
    SELECT * INTO saved FROM gmi.report_translation_artifacts
        WHERE owner_user_id=j.owner_user_id AND attempt_id=operation;
    IF execution.attempt_id IS NULL OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR execution.request_sha256 IS DISTINCT FROM j.request_sha256
       OR execution.created_at IS DISTINCT FROM j.execution_started_at
       OR state->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR state->>'attempt_id' IS DISTINCT FROM j.request_id::text
       OR state->>'request_sha256' IS DISTINCT FROM j.request_sha256
       OR state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v4'
       OR state#>>'{execution_budget,plan_sha256}' IS DISTINCT FROM execution.sha256
       OR state#>>'{original,report_id}' IS DISTINCT FROM j.report_id
       OR model.attempt_id IS NULL OR model.report_id IS DISTINCT FROM j.report_id
       OR model.policy IS DISTINCT FROM execution.plan->'translation_cost'
       OR model.progress IS DISTINCT FROM 'completed' OR model.slot_released IS DISTINCT FROM true
       OR model.created_at<j.execution_started_at OR model.updated_at>p_at
       OR saved.attempt_id IS NULL OR saved.report_id IS DISTINCT FROM j.report_id
       OR model.artifact_sha256 IS DISTINCT FROM saved.sha256
       OR saved.sha256 IS DISTINCT FROM encode(sha256(saved.content),'hex')
    THEN RAISE EXCEPTION 'Translation reference lacks saved completion.'; END IF;
    IF (SELECT count(*) FROM jsonb_array_elements(state->'stages') s
        WHERE s->>'stage'='language')<>1
    THEN RAISE EXCEPTION 'Translation reference language stage unavailable.'; END IF;
    SELECT s INTO language_stage FROM jsonb_array_elements(state->'stages') s WHERE s->>'stage'='language';
    IF language_stage->>'state' IS DISTINCT FROM 'settled'
       OR language_stage#>>'{execution,kind}' IS DISTINCT FROM 'translation'
       OR language_stage#>>'{execution,request,operation_id}' IS DISTINCT FROM operation::text
       OR language_stage#>>'{execution,request,stage}' IS DISTINCT FROM 'translation'
       OR language_stage#>>'{execution,request,model}' IS DISTINCT FROM model.policy->>'model'
       OR language_stage->'cost_policy' IS DISTINCT FROM model.policy
       OR (language_stage->>'actual_units')::bigint IS DISTINCT FROM model.settled_usd_nano
       OR model.settled_usd_nano IS NULL OR model.dispatched_at IS NULL
       OR (language_stage->>'settled_at')::timestamptz>p_at
    THEN RAISE EXCEPTION 'Translation reference differs from settled fees.'; END IF;
    SELECT a.* INTO original FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE a.owner_user_id=j.owner_user_id AND a.report_id=j.report_id
            AND a.artifact_kind='json' AND r.lifecycle_state='active';
    IF original.report_id IS NULL
       OR original.sha256 IS DISTINCT FROM state#>>'{original,content_sha256}'
       OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
       OR original.byte_count IS DISTINCT FROM octet_length(original.content)
       OR model.binding->>'owner_user_id' IS DISTINCT FROM j.owner_user_id::text
       OR model.binding->>'report_id' IS DISTINCT FROM j.report_id
       OR model.binding->>'canonical_sha256' IS DISTINCT FROM original.sha256
    THEN RAISE EXCEPTION 'Translation reference original bytes differ.'; END IF;
    language:=convert_from(original.content,'UTF8')::jsonb#>>'{descriptor,report_language}';
    document:=convert_from(saved.content,'UTF8')::jsonb;
    IF language IS NULL OR language NOT IN('en','zh-CN','zh-TW')
       OR model.binding->>'language' IS DISTINCT FROM language
       OR document->>'version' IS DISTINCT FROM 'saved-report-translation-v1'
       OR document->'binding' IS DISTINCT FROM model.binding
       OR document->>'attempt_id' IS DISTINCT FROM operation::text
       OR document->>'model' IS DISTINCT FROM model.policy->>'model'
       OR document->>'policy_version' IS DISTINCT FROM model.policy->>'version'
       OR document#>>'{presentation,language}' IS DISTINCT FROM language
       OR (document->>'completed_at')::timestamptz<model.created_at
       OR (document->>'completed_at')::timestamptz>model.updated_at
    THEN RAISE EXCEPTION 'Translation reference saved presentation differs.'; END IF;
    -- This is custody, not proof all reader units translated or a fresh grant.
    RETURN jsonb_build_object('kind','translation','report_id',j.report_id,
        'content_sha256',saved.sha256,'operation_id',operation);
END;
$translation_reference$;
"""


def validation(previous: str) -> str:
    return replace_once(
        previous,
        "        preceding:=finished;\n",
        """        IF expected_kind='translation' AND reference IS DISTINCT FROM gmi.product_job_translation_reference(j,finished)
        THEN RAISE EXCEPTION 'Product checkpoint translation reference differs.'; END IF;
        preceding:=finished;
""",
    )
