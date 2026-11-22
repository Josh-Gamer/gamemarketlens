"""SC62 event-only source funding and immutable accounting at publication."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact fragments of the SC61 catalog. No source, amount or SQL comes from a reader.
# ruff: noqa: E501

MODE = "full-source-reservation-v1"


def reservations(previous: str) -> str:
    value = replace_once(
        previous,
        "'accounting_wait','host_sources']",
        "'accounting_wait','host_sources','event_model_funding']",
    )
    value = replace_once(
        value,
        "    FOREACH field IN ARRAY ARRAY['search_quote','extract_quote'] LOOP",
        f"""    IF p_web ? 'event_model_funding' AND (
        p_web->>'event_model_funding' IS DISTINCT FROM '{MODE}' OR
        p_web->>'accounting_wait' IS DISTINCT FROM 'official-web-accounting-wait-v1')
    THEN RAISE EXCEPTION 'Event funding requires independent accounting.'; END IF;
    FOREACH field IN ARRAY ARRAY['search_quote','extract_quote'] LOOP""",
    )
    return replace_once(
        value,
        "        IF amount NOT BETWEEN 0 AND 9000000000000000",
        """        IF (p_web ? 'event_model_funding' AND (amount NOT BETWEEN 1 AND 8000000
            OR q->>'budget_accounting' IS DISTINCT FROM 'matched-log-full-reservation-v1'))
           OR amount NOT BETWEEN 0 AND 9000000000000000""",
    )


def event_pages(previous: str) -> str:
    prefix = "    IF attempt.attempt_id IS NULL\n       OR gmi.product_job_official_web_calls_ready(attempt.state) IS DISTINCT FROM true"
    value = replace_once(
        previous,
        "    stamp timestamptz; retained_until",
        "    policy jsonb; held bigint:=0; identifiers text[]:='{}';\n    stamp timestamptz; retained_until",
    )
    value = replace_once(
        value,
        prefix,
        f"""    SELECT e.plan#>'{{policy,official_web}}' INTO policy FROM gmi.automatic_research_plans e
        JOIN gmi.uniform_research_policies p ON p.revision=e.policy_revision AND p.policy=e.plan->'policy'
        JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=p.revision
        WHERE e.owner_user_id=p_owner AND e.attempt_id=p_attempt AND e.sha256=attempt.state#>>'{{execution_budget,plan_sha256}}'
            AND e.sha256=encode(sha256(e.content),'hex') AND e.plan=convert_from(e.content,'UTF8')::jsonb
            AND p.sha256=encode(sha256(p.content),'hex') AND p.policy=convert_from(p.content,'UTF8')::jsonb;
    IF attempt.attempt_id IS NULL OR (policy->>'event_model_funding' IS DISTINCT FROM '{MODE}'
       AND gmi.product_job_official_web_calls_ready(attempt.state) IS DISTINCT FROM true)""",
    )
    return replace_once(
        value,
        "    stamp:=clock_timestamp();",
        f"""    IF policy->>'event_model_funding'='{MODE}' THEN
        PERFORM gmi.validate_official_web_product_sources(attempt.state);
        IF attempt.state->>'closed_at' IS NOT NULL OR gmi.official_web_money_pending_internal() OR
           attempt.state#>'{{execution_budget,source_reservations}}' IS DISTINCT FROM gmi.official_web_policy_reservations(policy)
        THEN RAISE EXCEPTION 'Original source reservations unavailable.'; END IF;
        FOR row IN SELECT * FROM gmi.official_web_collection_records
            WHERE owner_user_id=p_owner AND attempt_id=p_attempt LOOP
            v:=row.record; b:=v->'binding';
            IF v->>'state' NOT IN('finished','released') OR v->>'failure' IN('web_permission','web_request_rejected')
               OR (v#>>'{{money,actual_usd_nano}}')::bigint>(b#>>'{{supplier_quote,reserve_usd_nano}}')::bigint
               OR (v#>>'{{credits,charged_credits}}')::numeric>1
               OR v#>>'{{snapshot,usage,status}}'='invalid'
               OR (v#>>'{{snapshot,usage,reported_credits}}')::numeric>1
               OR EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m WHERE m.operation_id=row.operation_id
                       AND (m.evidence IS DISTINCT FROM v->'money' OR m.owner_user_id<>p_owner
                         OR m.binding_sha256<>row.binding_sha256 OR m.receipt_sha256<>encode(sha256(m.content),'hex')
                         OR m.evidence IS DISTINCT FROM convert_from(m.content,'UTF8')::jsonb))
               OR (v->>'money' IS NOT NULL AND NOT EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m
                      WHERE m.operation_id=row.operation_id AND m.evidence=v->'money'))
               OR EXISTS(SELECT 1 FROM gmi.administration_web_log_evidence l WHERE l.operation_id=row.operation_id
                    AND (v#>>'{{credits,evidence_sha256}}' IS DISTINCT FROM l.receipt_sha256 OR
                         (v->>'money' IS NULL AND NOT v ? 'budget_assessment')))
            THEN RAISE EXCEPTION 'Event source dispatch or accounting needs recovery.'; END IF;
            IF v->>'state'='finished' AND v#>>'{{observation,receipt,request_id}}' IS NOT NULL THEN
                IF v#>>'{{observation,receipt,request_id}}'=ANY(identifiers)
                THEN RAISE EXCEPTION 'Duplicate supplier response identity.'; END IF;
                identifiers:=array_append(identifiers,v#>>'{{observation,receipt,request_id}}');
            END IF;
            IF v->>'state'='finished' AND v->>'money' IS NULL AND NOT v ? 'budget_assessment' THEN
                IF v->>'snapshot' IS NULL OR v->>'failure' IS NOT NULL OR v->>'credits' IS NOT NULL
                   OR v#>>'{{observation,receipt,request_id_status}}' IS DISTINCT FROM 'reported'
                   OR v#>>'{{observation,receipt,request_id}}' IS NULL
                THEN RAISE EXCEPTION 'Event source lacks a bounded, identifiable response.'; END IF;
                held:=held+(b#>>'{{supplier_quote,reserve_usd_nano}}')::bigint;
            END IF;
        END LOOP;
        IF held>0 AND (held>16000000 OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_control g
            JOIN gmi.research_cost_owners a ON a.owner_user_id=p_owner
            WHERE g.singleton=1 AND g.enabled AND a.eligible AND g.held_units>=held AND a.held_units>=held))
        THEN RAISE EXCEPTION 'Account or site lost the original source holds.'; END IF;
    END IF;
    stamp:=clock_timestamp();""",
    )


def later_model_phase(previous: str) -> str:
    """Only the two event roles may precede source accounting."""
    return replace_once(
        previous,
        "    phase_end:=(value#>>'{current,deadline_at}')::timestamptz;",
        f"""    IF p_kind IN('strategy','translation') AND EXISTS(
        SELECT 1 FROM gmi.automatic_research_plans e WHERE e.owner_user_id=p_owner AND e.attempt_id=p_request
            AND e.plan#>>'{{policy,official_web,event_model_funding}}'='{MODE}')
        AND gmi.product_job_official_web_calls_ready(state) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Later model phases require posted source accounting.'; END IF;
    phase_end:=(value#>>'{{current,deadline_at}}')::timestamptz;""",
    )


def saved_metadata(previous: str) -> str:
    """An opted-in saved review may carry its original projected journal seal."""
    value = replace_once(
        previous,
        "    v jsonb; snapshot jsonb;",
        "    funding boolean; history jsonb; proof jsonb;\n    v jsonb; snapshot jsonb;",
    )
    value = replace_once(
        value,
        "    FOR row IN SELECT",
        f"""    SELECT plan#>>'{{policy,official_web,event_model_funding}}'='{MODE}' INTO funding
        FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT convert_from(content,'UTF8')::jsonb INTO history FROM gmi.saved_news_outcomes
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    FOR row IN SELECT""",
    )
    return replace_once(
        value,
        "        result:=result||jsonb_build_array(jsonb_build_object(",
        f"""        proof:=NULL;
        IF funding AND ((history IS NULL AND v->>'state'='finished' AND v->>'money' IS NULL AND NOT v ? 'budget_assessment')
            OR EXISTS(SELECT 1 FROM jsonb_array_elements(history->'web') saved
                WHERE saved->>'operation_id'=row.operation_id::text AND saved ? 'reservation_at_review')) THEN
            SELECT jsonb_build_object('version','{MODE}',
                'quote_sha256',encode(sha256(gmi.news_binding_canonical(v#>'{{binding,supplier_quote}}',0)),'hex'),
                'journal_sha256',event.record_sha256,'reserved_usd_nano',v#>'{{binding,supplier_quote,reserve_usd_nano}}')
                INTO STRICT proof FROM gmi.official_web_collection_events event WHERE event.owner_user_id=p_owner
                    AND event.operation_id=row.operation_id AND event.revision=4 AND event.action='project';
            -- The source bytes and original journal seal are immutable. Later accounting
            -- appends its own evidence and must not rewrite the published snapshot.
            v:=(v-'budget_assessment')||jsonb_build_object('money',NULL);
        END IF;
        result:=result||jsonb_build_array((CASE WHEN proof IS NULL THEN '{{}}'::jsonb
                ELSE jsonb_build_object('reservation_at_review',proof) END)||jsonb_build_object(""",
    )
