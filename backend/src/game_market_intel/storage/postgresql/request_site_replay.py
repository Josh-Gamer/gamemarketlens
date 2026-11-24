"""Rebuild the saved request's site proof at each source and publication boundary."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.verified_official_sites import CHECK_POLICY

# Fixed predecessor fragments; source records remain owner-scoped.
# ruff: noqa: E501


def source_selector(definition: str) -> str:
    sql = replace_once(
        definition,
        " raw_url text; target text; extra jsonb;",
        " raw_url text; target text; extra jsonb; req jsonb:=p_mode->'request_receipt';"
        " expected jsonb:=p_mode->'request_binding'; rb jsonb; rd jsonb; rp jsonb;",
    )
    anchor = "    IF NOT COALESCE(upgraded,false) AND p_mode IS DISTINCT FROM to_jsonb"
    sql = replace_once(
        sql,
        anchor,
        """
    IF (req IS NULL) IS DISTINCT FROM (expected IS NULL)
    THEN RAISE EXCEPTION 'Incomplete request origin custody.'; END IF;
    IF req IS NOT NULL THEN
        rb:=req->'binding'; rd:=rb->'declaration'; rp:=req->'verification';
        IF upgraded IS DISTINCT FROM true OR jsonb_typeof(req) IS DISTINCT FROM 'object'
           OR req-ARRAY['binding','verification']<>'{}'::jsonb
           OR jsonb_typeof(expected) IS DISTINCT FROM 'object'
           OR NOT expected ?& ARRAY['owner_user_id','attempt_id','operation_id','request_sha256',
               'plan_sha256','report_id','bound_at']
           OR jsonb_typeof(rb) IS DISTINCT FROM 'object' OR jsonb_typeof(rd) IS DISTINCT FROM 'object'
           OR jsonb_typeof(rp) IS DISTINCT FROM 'object'
           OR NOT rb ?& ARRAY['owner_user_id','attempt_id','request_sha256','operation_id','plan_sha256',
               'original_sha256','source_id','report_id','locator','declaration']
           OR (expected-'bound_at') IS DISTINCT FROM
               (rb-ARRAY['original_sha256','source_id','locator','declaration'])
           OR rb->>'original_sha256' IS DISTINCT FROM encode(sha256(p_original),'hex')
           OR rb->>'report_id' IS DISTINCT FROM (convert_from(p_original,'UTF8')::jsonb)#>>'{report,report_id}'
           OR rd->>'identity_stream' IS DISTINCT FROM rp->>'identity_stream'
           OR rd->>'provider_source_id' IS DISTINCT FROM rp->>'provider_source_id'
           OR rd->>'declared_url' IS DISTINCT FROM rp->>'declared_url'
           OR rd->'synthetic' IS DISTINCT FROM rp->'synthetic'
           OR NOT (rd ?& ARRAY['source_sha256','observed_at'])
           OR ((rp->>'checked_at')::timestamptz >= (rd->>'observed_at')::timestamptz
               AND (rp->>'checked_at')::timestamptz >= (expected->>'bound_at')::timestamptz)
               IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Saved site receipt differs from the original request.'; END IF;
        -- Reuse the catalog's existing page/certificate/purpose checks on this receipt
        -- alone. The subsequent static lookup still uses the unchanged frozen policy.
        DECLARE p_web jsonb:=(p_mode->'web') || jsonb_build_object('origin_verifications',jsonb_build_array(rp));
        BEGIN
"""
        + replace_once(
            CHECK_POLICY,
            "FROM jsonb_array_elements(proofs) proof\n                    GROUP BY proof->>'identity_stream',proof->>'provider_source_id',proof->>'final_url'",
            "FROM jsonb_array_elements(proofs) q(item)\n                    GROUP BY q.item->>'identity_stream',q.item->>'provider_source_id',q.item->>'final_url'",
        )
        + """
        END;
    END IF;
"""
        + anchor,
    )
    anchor = "                IF proof IS NULL THEN CONTINUE; END IF;"
    sql = replace_once(
        sql,
        anchor,
        """
                IF proof IS NULL AND req IS NOT NULL
                   AND rb->>'source_id'=sid AND rb->>'locator'=locator
                   AND rd->>'identity_stream'=stream AND rd->>'provider_source_id'=source->>'provider_source_id'
                   AND rd->>'declared_url'=raw_url AND rp->>'final_url'=target
                   AND rd->>'source_sha256'=source->>'content_sha256'
                   AND (rd->>'observed_at')::timestamptz=(source->>'retrieved_at')::timestamptz
                   AND rd->'synthetic'=source->'synthetic'
                   AND (rp->>'checked_at')::timestamptz<=as_of_time
                   AND (rp->>'valid_until')::timestamptz>use_until
                   AND (p_mode#>>'{web,page_permission,expires_at}' IS NULL OR
                      (p_mode#>>'{web,page_permission,expires_at}')::timestamptz>=use_until)
                   AND (p_mode#>>'{web,page_permission,retention_until}' IS NULL OR
                      (p_mode#>>'{web,page_permission,retention_until}')::timestamptz>use_until)
                THEN
                    proof:=rp;
                    extra:=jsonb_build_object('request_receipt_sha256',encode(sha256(gmi.news_binding_canonical(req,0)),'hex'));
                END IF;
"""
        + anchor,
    )
    return replace_once(
        sql,
        "extra:=jsonb_build_object('final_url',target,",
        "extra:=extra||jsonb_build_object('final_url',target,",
    )


def read_news(previous: str) -> str:
    return replace_once(
        previous,
        "    RETURN result;",
        """
    RETURN COALESCE((
        SELECT result || jsonb_build_object('site_receipt',jsonb_build_object(
            'content',encode(r.receipt,'hex'),'sha256',r.receipt_sha256))
        FROM gmi.request_site_checks r
        WHERE r.owner_user_id=p_owner AND r.attempt_id=p_attempt AND r.state='verified'
          AND r.binding->>'plan_sha256'=p_execution
          AND r.binding->>'original_sha256'=result#>>'{attempt,original,content_sha256}'
          AND r.binding->>'report_id'=result#>>'{attempt,original,report_id}'
    ), result);""",
    )


def scoped(previous: str) -> str:
    anchor = "'until',gmi.news_binding_time(started+interval '240 seconds')) "
    extra = """
      || CASE WHEN input ? 'site_receipt' THEN jsonb_build_object(
        'request_receipt',convert_from(decode(input#>>'{site_receipt,content}','hex'),'UTF8')::jsonb,
        'request_binding',jsonb_build_object('owner_user_id',execution.owner_user_id,'attempt_id',execution.attempt_id,
          'operation_id',(SELECT k.binding->'operation_id' FROM gmi.request_site_checks k
            WHERE k.owner_user_id=execution.owner_user_id AND k.attempt_id=execution.attempt_id AND k.state='verified'),
          'request_sha256',execution.request_sha256,'plan_sha256',execution.sha256,
          'report_id',input#>>'{attempt,original,report_id}','bound_at',input#>>'{attempt,original,bound_at}'))
        ELSE '{}'::jsonb END """
    return replace_once(previous, anchor, anchor + extra)


def reservations(previous: str) -> str:
    anchor = "    IF p_web->>'host_sources'='verified-official-sites-v3' THEN"
    validation = """
    IF p_web ? 'origin_refresh' THEN
        DECLARE item jsonb; subject jsonb; grant_doc jsonb; rights jsonb; page jsonb:=p_web->'page_permission';
        BEGIN
            IF p_web->>'host_sources' IS DISTINCT FROM 'verified-official-sites-v3'
              OR jsonb_typeof(p_web->'origin_refresh') IS DISTINCT FROM 'array'
              OR jsonb_array_length(p_web->'origin_refresh') NOT BETWEEN 1 AND 32
              OR NOT COALESCE(page @> '{"collection":true,"storage":true,"model_text":true,"display":true,"export":true}'::jsonb,false)
              OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_web->'origin_refresh') v
                  GROUP BY v#>>'{subject,identity_stream}',v#>>'{subject,provider_source_id}',v#>>'{subject,final_url}' HAVING count(*)>1)
            THEN RAISE EXCEPTION 'Invalid origin refresh inventory.'; END IF;
            FOR item IN SELECT value FROM jsonb_array_elements(p_web->'origin_refresh') LOOP
                subject:=item->'subject'; grant_doc:=item->'site_grant'; rights:=grant_doc->'permission';
                IF item-ARRAY['subject','site_grant'] IS DISTINCT FROM '{}'::jsonb
                    OR grant_doc-ARRAY['host','permission'] IS DISTINCT FROM '{}'::jsonb
                    OR NOT COALESCE(subject ?& ARRAY['identity_stream','provider_source_id','final_url','page_sha256','subject_evidence_sha256','synthetic'],false)
                    OR subject-ARRAY['identity_stream','provider_source_id','final_url','page_sha256','subject_evidence_sha256','synthetic']<>'{}'::jsonb
                    OR COALESCE(subject->>'identity_stream','') NOT IN ('wikidata','igdb','steam_store')
                    OR COALESCE(subject->>'provider_source_id','') !~ (CASE WHEN subject->>'identity_stream'='wikidata'
                        THEN '^Q[1-9][0-9]{0,15}$' ELSE '^[1-9][0-9]{0,15}$' END)
                    OR COALESCE(subject->>'page_sha256','') !~ '^[0-9a-f]{64}$'
                    OR COALESCE(subject->>'subject_evidence_sha256','') !~ '^[0-9a-f]{64}$'
                    OR gmi.official_web_host_from_url(subject->>'final_url') IS NULL
                    OR gmi.official_web_host_from_url(subject->>'final_url') IS DISTINCT FROM grant_doc->>'host'
                    OR jsonb_typeof(subject->'synthetic') IS DISTINCT FROM 'boolean'
                    OR subject->'synthetic' IS DISTINCT FROM page->'synthetic' OR rights->'synthetic' IS DISTINCT FROM page->'synthetic'
                    OR NOT COALESCE(rights @> '{"collection":true,"storage":true,"model_text":true,"display":true,"export":true}'::jsonb,false)
                    OR ((page->>'model_metrics')::boolean AND NOT (rights->>'model_metrics')::boolean)
                    OR (rights->>'retention_until' IS NOT NULL AND
                        (page->>'retention_until' IS NULL OR (page->>'retention_until')::timestamptz>(rights->>'retention_until')::timestamptz))
                THEN RAISE EXCEPTION 'Invalid reviewed page or site use license.'; END IF;
                -- The provider quotes are unchanged. The outer policy validates
                -- them once after every site's separate license has been checked.
                IF jsonb_typeof(rights) IS DISTINCT FROM 'object'
                    OR NOT rights ?& ARRAY['authorization_reference','expires_at','retention_until','model_metrics']
                    OR rights-ARRAY['authorization_reference','expires_at','retention_until','model_metrics','model_text',
                        'collection','storage','display','export','synthetic'] <> '{}'::jsonb
                    OR jsonb_typeof(rights->'authorization_reference') IS DISTINCT FROM 'string'
                    OR length(rights->>'authorization_reference') NOT BETWEEN 1 AND 160
                    OR jsonb_typeof(rights->'model_metrics') IS DISTINCT FROM 'boolean'
                    OR jsonb_typeof(rights->'expires_at') NOT IN ('string','null')
                    OR jsonb_typeof(rights->'retention_until') NOT IN ('string','null')
                    OR NOT isfinite((rights->>'expires_at')::timestamptz)
                    OR NOT isfinite((rights->>'retention_until')::timestamptz)
                    OR (rights->>'retention_until')::timestamptz <= (rights->>'expires_at')::timestamptz
                THEN RAISE EXCEPTION 'Invalid reviewed site license fields.'; END IF;
            END LOOP;
            p_web:=p_web-'origin_refresh';
        END;
    END IF;
"""
    return replace_once(previous, anchor, validation + anchor)
