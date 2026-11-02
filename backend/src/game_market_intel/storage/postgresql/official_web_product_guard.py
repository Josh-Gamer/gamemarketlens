"""Private persisted source inventory guard; no dispatch or fee recovery grant.

A projection must match the owned committed journal. A missing receipt cannot
erase a registered request, and zero reservations never establish settlement.
"""
# Fixed SQL only. Installation and runtime permissions remain separate.
# ruff: noqa: E501

SIGNATURE = "validate_official_web_product_sources(jsonb)"
VALIDATE = """
CREATE FUNCTION gmi.validate_official_web_product_sources(p_state jsonb)
RETURNS void LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_product_sources$
DECLARE budget jsonb; charge jsonb; receipt jsonb; record jsonb; binding jsonb;
    source_index integer; journal bytea; journals bytea[];
    owner uuid; attempt uuid; cancelled timestamptz; closed timestamptz;
    created timestamptz; verified timestamptz; deadline timestamptz;
BEGIN
    budget:=p_state->'execution_budget';
    IF budget->>'version' IS DISTINCT FROM 'automatic-product-v6' THEN
        IF p_state ? 'source_charges'
        THEN RAISE EXCEPTION 'Legacy product cannot add web charges.'; END IF;
        RETURN;
    END IF;
    PERFORM gmi.official_web_reservation_risk(budget->'source_reservations');
    IF p_state->>'kind' IS DISTINCT FROM 'report'
       OR jsonb_typeof(p_state->'source_charges') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_state->'source_charges')<>2
    THEN RAISE EXCEPTION 'Web product source inventory unavailable.'; END IF;
    owner:=(p_state->>'owner_user_id')::uuid; attempt:=(p_state->>'attempt_id')::uuid;
    created:=(p_state->>'created_at')::timestamptz;
    closed:=(p_state->>'closed_at')::timestamptz;
    verified:=(p_state#>>'{result,verified_at}')::timestamptz;
    deadline:=created+make_interval(secs=>gmi.automatic_product_seconds(budget));
    IF owner IS NULL OR attempt IS NULL OR created IS NULL OR NOT isfinite(created)
    THEN RAISE EXCEPTION 'Web product source parent unavailable.'; END IF;
    FOR source_index IN 0..1 LOOP
        charge:=p_state->'source_charges'->source_index;
        IF jsonb_typeof(charge) IS DISTINCT FROM 'object'
           OR NOT charge ?& ARRAY['reservation','receipt','cancelled_at']
           OR charge-ARRAY['reservation','receipt','cancelled_at']<>'{}'::jsonb
           OR charge->'reservation' IS DISTINCT FROM budget->'source_reservations'->source_index
           OR COALESCE(jsonb_typeof(charge->'receipt'),'') NOT IN ('null','object')
           OR COALESCE(jsonb_typeof(charge->'cancelled_at'),'') NOT IN ('null','string')
        THEN RAISE EXCEPTION 'Web product charge differs from its reservation.'; END IF;
        receipt:=charge->'receipt';
        cancelled:=(charge->>'cancelled_at')::timestamptz;
        -- A product admits one call per source; ambiguous custody fails closed.
        SELECT array_agg(r.content) INTO journals FROM gmi.official_web_collection_records r
            WHERE r.owner_user_id=owner AND r.attempt_id=attempt
              AND r.record#>>'{binding,request,version}'=
                CASE source_index WHEN 0 THEN 'official-web-search-v1' ELSE 'official-web-extract-v1' END;
        IF cardinality(journals)>1
        THEN RAISE EXCEPTION 'Web product source custody is ambiguous.'; END IF;
        journal:=journals[1];
        IF receipt='null'::jsonb THEN
            IF journal IS NOT NULL
               OR (closed IS NOT NULL AND cancelled IS NULL)
               OR (cancelled IS NOT NULL AND (closed IS NULL OR NOT isfinite(cancelled)
                    OR cancelled<created OR cancelled>closed))
               OR (verified IS NOT NULL AND cancelled IS NULL)
            THEN RAISE EXCEPTION 'Web product cannot discard unresolved source work.'; END IF;
        ELSE
            IF cancelled IS NOT NULL OR journal IS NULL
               OR receipt IS DISTINCT FROM gmi.official_web_product_receipt_internal(journal)
            THEN RAISE EXCEPTION 'Web product receipt lacks exact saved custody.'; END IF;
            record:=convert_from(journal,'UTF8')::jsonb; binding:=record->'binding';
            IF binding->>'owner_user_id' IS DISTINCT FROM owner::text
               OR binding->>'attempt_id' IS DISTINCT FROM attempt::text
               OR binding->>'request_sha256' IS DISTINCT FROM p_state->>'request_sha256'
               OR binding->>'parent_execution_sha256' IS DISTINCT FROM budget->>'plan_sha256'
               OR encode(sha256(gmi.news_binding_canonical(binding->'supplier_quote',0)),'hex')
                    IS DISTINCT FROM charge#>>'{reservation,quote_sha256}'
               OR binding#>'{supplier_quote,reserve_usd_nano}'
                    IS DISTINCT FROM charge#>'{reservation,reserved_units}'
               OR (receipt->>'created_at')::timestamptz<created
               OR (binding->>'deadline_at')::timestamptz>deadline
               OR (receipt->>'dispatched_at')::timestamptz>=deadline
               OR (closed IS NOT NULL AND
                    ((receipt->>'created_at')::timestamptz>closed
                     OR (receipt->>'dispatched_at')::timestamptz>closed))
               OR (verified IS NOT NULL AND (
                    record->>'state' NOT IN ('finished','released')
                    OR (record->>'state'='finished' AND record->'money'='null'::jsonb
                        AND NOT record ? 'budget_assessment')
                    OR (receipt->>'completed_at')::timestamptz>verified
                    OR (receipt#>>'{budget_assessment,assessed_at}')::timestamptz>verified
                    OR (NOT receipt ? 'budget_assessment'
                        AND (receipt#>>'{money,verified_at}')::timestamptz>verified)))
            THEN RAISE EXCEPTION 'Web product source binding or completion differs.'; END IF;
        END IF;
    END LOOP;
END;
$web_product_sources$;
"""
