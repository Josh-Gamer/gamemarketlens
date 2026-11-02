"""Inactive commercial continuation over the exact C predecessor.

Current account, policy, fee and saved-result checks remain mandatory. Commercial
source work adds no daily model operation and cannot revive an unknown dispatch.
These definitions are not installed or granted by importing this module.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed, count-checked successor definitions; no caller-selected SQL.
# ruff: noqa: E501
READY_SIGNATURE = "product_job_commercial_calls_ready(gmi.product_jobs,jsonb)"
READY = """
CREATE FUNCTION gmi.product_job_commercial_calls_ready(j gmi.product_jobs,cp jsonb)
RETURNS boolean LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $commercial_calls_ready$
DECLARE p gmi.gamalytic_collection_phases%ROWTYPE; item jsonb; call_ids uuid[]:='{}';
    record gmi.gamalytic_collection_records%ROWTYPE; quota gmi.gamalytic_allowance_requests%ROWTYPE;
    phase_clock jsonb; policy_hash text;
BEGIN
    IF j.owner_user_id IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR cp->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'
    THEN RETURN false; END IF;
    SELECT u.sha256 INTO policy_hash FROM gmi.automatic_research_plans e
        JOIN gmi.uniform_research_policies u ON u.revision=e.policy_revision
        WHERE e.owner_user_id=j.owner_user_id AND e.attempt_id=j.request_id;
    IF policy_hash IS NULL THEN RETURN false; END IF;
    FOR p IN SELECT * FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id LOOP
        SELECT c-ARRAY['completed_at','reference'] INTO phase_clock
            FROM jsonb_array_elements(cp->'completed') c WHERE c->>'phase'=p.phase;
        IF phase_clock IS NULL AND cp#>>'{current,phase}'=p.phase THEN phase_clock:=cp->'current'; END IF;
        IF phase_clock IS NULL OR p.sha256 IS DISTINCT FROM encode(sha256(p.content),'hex')
           OR p.binding IS DISTINCT FROM convert_from(p.content,'UTF8')::jsonb
           OR p.binding->>'request_sha256' IS DISTINCT FROM j.request_sha256
           OR p.binding->>'execution_sha256' IS DISTINCT FROM cp->>'plan_sha256'
           OR p.binding->>'policy_sha256' IS DISTINCT FROM policy_hash
           OR p.binding#>>'{preview,phase,phase}' IS DISTINCT FROM phase_clock->>'phase'
           OR (p.binding#>>'{preview,phase,started_at}')::timestamptz IS DISTINCT FROM (phase_clock->>'started_at')::timestamptz
           OR (p.binding#>>'{preview,phase,deadline_at}')::timestamptz IS DISTINCT FROM (phase_clock->>'deadline_at')::timestamptz
        THEN RETURN false; END IF;
        FOR item IN SELECT jsonb_array_elements(gmi.gamalytic_phase_calls_internal(p.content)) LOOP
            IF (item->>'operation_id')::uuid=ANY(call_ids) THEN RETURN false; END IF;
            call_ids:=array_append(call_ids,(item->>'operation_id')::uuid);
            SELECT * INTO record FROM gmi.gamalytic_collection_records WHERE operation_id=(item->>'operation_id')::uuid;
            SELECT * INTO quota FROM gmi.gamalytic_allowance_requests WHERE operation_id=(item->>'operation_id')::uuid;
            IF record.operation_id IS NULL THEN
                -- No registration means no allowed dispatch; a partial quota
                -- transaction is never interpreted as a fresh call.
                IF quota.operation_id IS NOT NULL THEN RETURN false; END IF;
                CONTINUE;
            END IF;
            IF quota.operation_id IS NULL
               OR record.owner_user_id IS DISTINCT FROM j.owner_user_id OR record.attempt_id IS DISTINCT FROM j.request_id
               OR record.binding IS DISTINCT FROM item
               OR record.binding_sha256 IS DISTINCT FROM encode(sha256(record.binding_content),'hex')
               OR record.binding IS DISTINCT FROM convert_from(record.binding_content,'UTF8')::jsonb
               OR record.receipt->>'binding_sha256' IS DISTINCT FROM record.binding_sha256
               OR quota.owner_user_id IS DISTINCT FROM j.owner_user_id OR quota.attempt_id IS DISTINCT FROM j.request_id
               OR quota.binding_sha256 IS DISTINCT FROM record.binding_sha256
               OR quota.allowance_sha256 IS DISTINCT FROM item->>'supplier_allowance_sha256'
               OR NOT COALESCE(
                    (record.receipt->>'state'='reserved' AND quota.state='reserved')
                    OR (record.receipt->>'state'='settled' AND quota.state='finished')
                    OR (record.receipt->>'state'='released' AND quota.state IN('released','denied'))
                    OR (record.receipt->>'state'='dispatched' AND quota.state='dispatched'
                        AND item->>'source_charge'='explicitly-included-no-incremental-charge'
                        AND record.receipt->'spent_usd_nano'='null'::jsonb
                        AND record.receipt->'observation'='null'::jsonb
                        AND record.receipt->'outcome'='null'::jsonb
                        AND record.snapshot IS NULL),false)
            THEN RETURN false; END IF;
        END LOOP;
    END LOOP;
    -- A new claim may omit an included-price unknown dispatch, never resend it.
    -- The publisher independently requires a dispatch predating that claim.
    -- Returned-but-unpublished responses remain a hard stop (possibly denial).
    RETURN NOT EXISTS(SELECT 1 FROM gmi.gamalytic_collection_records
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND NOT(operation_id=ANY(call_ids)))
        AND NOT EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_requests
        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id AND NOT(operation_id=ANY(call_ids)));
END;
$commercial_calls_ready$;
"""


def eligible(previous: str) -> str:
    changes = (
        (
            "translation_reference jsonb;",
            "translation_reference jsonb; core_completed integer; commercial_ready boolean:=true; commercial_saved boolean:=false; sealed_at timestamptz;",
        ),
        (
            "        IF plan->>'version'='automatic-research-plan-v5' THEN",
            "        IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6') THEN",
        ),
        (
            "                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);\n",
            """                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
                SELECT count(*) INTO core_completed FROM jsonb_array_elements(checkpoint_value->'completed') c
                    WHERE c->>'phase' NOT IN('commercial_target','commercial_comparisons');
                IF plan->>'version'='automatic-research-plan-v6' THEN
                    commercial_ready:=gmi.product_job_commercial_calls_ready(j,checkpoint_value);
                    IF checkpoint_value#>>'{current,phase}' IN('commercial_target','commercial_comparisons')
                       AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz<=stamp THEN
                        SELECT published_at INTO sealed_at FROM gmi.gamalytic_collection_phases
                            WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id
                                AND phase=checkpoint_value#>>'{current,phase}';
                        IF sealed_at IS NOT NULL AND sealed_at<=stamp THEN
                            PERFORM gmi.product_job_commercial_reference(j,checkpoint_value->'current',sealed_at);
                            commercial_saved:=true;
                        ELSIF sealed_at IS NULL AND commercial_ready THEN
                            -- Eligibility only: after a new claim, the expiry
                            -- finalizer rechecks current authority and journals.
                            commercial_saved:=EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases p
                                WHERE p.owner_user_id=j.owner_user_id AND p.attempt_id=j.request_id
                                    AND p.phase=checkpoint_value#>>'{current,phase}'
                                    AND p.result_content IS NULL
                                    AND p.registered_at>=(checkpoint_value#>>'{current,started_at}')::timestamptz
                                    AND p.registered_at<(checkpoint_value#>>'{current,deadline_at}')::timestamptz)
                                OR NOT EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases p
                                    WHERE p.owner_user_id=j.owner_user_id AND p.attempt_id=j.request_id
                                        AND p.phase=checkpoint_value#>>'{current,phase}');
                        END IF;
                    END IF;
                END IF;
""",
        ),
        (
            "IF checkpoint_value#>>'{completed,1,phase}'='competition_collection' THEN",
            """IF EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') c
                    WHERE c->>'phase'='competition_collection') THEN""",
        ),
        (
            """    IF plan->>'version'='automatic-research-plan-v5' THEN
        IF translation_reference IS NOT NULL THEN""",
            """    IF plan->>'version' IN('automatic-research-plan-v5','automatic-research-plan-v6') THEN
        IF commercial_ready IS DISTINCT FROM true THEN RETURN false; END IF;
        IF plan->>'version'='automatic-research-plan-v6' AND core_completed=0 THEN
            -- Untouched target/research work may survive reauthentication.
            -- Its entered clock and same product reservation remain fixed.
            RETURN COALESCE(checkpoint_value IS NOT NULL AND original='null'::jsonb AND j.report_id IS NULL
                AND (checkpoint_value->'current'='null'::jsonb OR (
                    checkpoint_value#>>'{current,phase}' IN('commercial_target','research')
                    AND ((checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp OR commercial_saved)))
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(stages) s WHERE s->>'state' IS DISTINCT FROM 'planned')
                AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
                AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs WHERE owner_user_id=j.owner_user_id AND product_attempt_id=j.request_id)
                AND NOT EXISTS(SELECT 1 FROM gmi.news_collection_runs WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id)
                AND (plan->'translation_cost'='null'::jsonb OR EXISTS(
                    SELECT 1 FROM gmi.report_translation_control WHERE singleton=1 AND enabled AND policy=plan->'translation_cost')),false);
        END IF;
        IF translation_reference IS NOT NULL THEN""",
        ),
        *(
            (
                f"AND jsonb_array_length(checkpoint_value->'completed') IN({bounds})",
                f"AND core_completed IN({bounds})",
            )
            for bounds in ("4,5", "3,4", "2,3", "1,2")
        ),
        (
            """                (checkpoint_value#>'{current,phase}'=
                    checkpoint_value#>'{inventory,phases}'->jsonb_array_length(checkpoint_value->'completed')->'phase'
                    AND (checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp))""",
            """                (checkpoint_value#>'{current,phase}'=
                    checkpoint_value#>'{inventory,phases}'->jsonb_array_length(checkpoint_value->'completed')->'phase'
                    AND ((checkpoint_value#>>'{current,deadline_at}')::timestamptz>stamp OR commercial_saved)))""",
        ),
        (
            "AND checkpoint_value#>>'{completed,0,phase}'='research'",
            """AND EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') c
                WHERE c->>'phase'='research')""",
        ),
        (
            "=jsonb_array_length(checkpoint_value->'completed')",
            "=core_completed",
        ),
        (
            "((jsonb_array_length(checkpoint_value->'completed')=1",
            "((core_completed=1",
        ),
        (
            "(jsonb_array_length(checkpoint_value->'completed')=2",
            "(core_completed=2",
        ),
        (
            "AND checkpoint_value#>>'{completed,1,phase}'='competition_collection'",
            """AND EXISTS(SELECT 1 FROM jsonb_array_elements(checkpoint_value->'completed') c
                        WHERE c->>'phase'='competition_collection')""",
        ),
        (
            "AND checkpoint_value#>'{completed,1,reference}'=collection_reference",
            """AND (SELECT c->'reference' FROM jsonb_array_elements(checkpoint_value->'completed') c
                        WHERE c->>'phase'='competition_collection')=collection_reference""",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def resume(previous: str) -> str:
    previous = replace_once(
        previous,
        "        PERFORM gmi.enter_product_job_next_phase(p_owner,p_request);",
        """        IF convert_from(job.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,phase}'
                IN('commercial_target','commercial_comparisons')
           AND (convert_from(job.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,deadline_at}')::timestamptz
                <=clock_timestamp()
           AND EXISTS(SELECT 1 FROM gmi.gamalytic_collection_phases p
               WHERE p.owner_user_id=p_owner AND p.attempt_id=p_request
                   AND p.phase=convert_from(job.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,phase}') THEN
            -- Registered journals can close under this claim. An absent phase
            -- remains current until the worker reconstructs and seals it.
            PERFORM gmi.expire_automatic_gamalytic_phase(p_owner,p_request,
                convert_from(job.execution_checkpoint_content,'UTF8')::jsonb->>'plan_sha256',
                convert_from(job.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,phase}');
            PERFORM gmi.handoff_product_job_commercial(p_owner,p_request,
                convert_from(job.execution_checkpoint_content,'UTF8')::jsonb#>>'{current,phase}');
        END IF;
        PERFORM gmi.enter_product_job_next_phase(p_owner,p_request);""",
    )
    value = replace_once(
        previous,
        """    IF EXISTS(SELECT 1 FROM jsonb_array_elements(a->'stages') s
        WHERE s->>'stage'='strategic_synthesis' AND s->>'state'='planned') THEN""",
        """    IF jsonb_typeof(a->'original')='object' AND EXISTS(SELECT 1 FROM jsonb_array_elements(a->'stages') s
        WHERE s->>'stage'='strategic_synthesis' AND s->>'state'='planned') THEN""",
    )
    return replace_once(
        value,
        "IF a#>>'{execution_budget,version}'='automatic-product-v4'",
        "IF a#>>'{execution_budget,version}' IN('automatic-product-v4','automatic-product-v5')",
    )
