"""Current shared monetary reservations. Uses financial operations, including unlinked legacy work.

A model's product-day charge and owner total project the same liability.
The original definitions are frozen for historical upgrades. SC172 also
includes read-only experiment liabilities in the same statement snapshot.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# Fixed, restricted SQL; the page cursor never changes the aggregate.
# ruff: noqa: E501

SIGNATURE = "read_administration_risk_inventory(uuid,text,uuid,text)"

# Older research operations have no reservation timestamp. Where available show
# the original product binding time explicitly as a proxy. Keep missing dates.
MODEL_OPERATIONS = """
    SELECT r.owner_user_id,'research'::text AS kind,r.operation_id,s.stage,s.units,
        s.state,r.closed AS ended,NULL::timestamptz AS reserved_at
    FROM gmi.research_cost_operations r CROSS JOIN LATERAL (VALUES
        ('extraction',r.extraction_state,r.extraction_reserved,r.extraction_spent),
        ('synthesis',r.synthesis_state,r.synthesis_reserved,r.synthesis_spent)
    ) s(stage,state,units,spent)
    WHERE s.state IN ('reserved','dispatched') AND s.spent IS NULL
    UNION ALL
    SELECT r.owner_user_id,'news',r.operation_id,s.stage,s.units,s.state,r.closed,r.created_at
    FROM gmi.news_model_operations r CROSS JOIN LATERAL (VALUES
        ('extraction',r.extraction_state,r.extraction_reserved,r.extraction_spent),
        ('synthesis',r.synthesis_state,r.synthesis_reserved,r.synthesis_spent)
    ) s(stage,state,units,spent)
    WHERE s.state IN ('reserved','dispatched') AND s.spent IS NULL
    UNION ALL
    SELECT t.owner_user_id,'translation',t.attempt_id,'translation',t.reserved_units,
        t.progress,t.slot_released,t.created_at
    FROM gmi.report_translation_attempts t
    WHERE t.progress IN ('reserved','dispatched','uncertain') AND t.settled_usd_nano IS NULL
    UNION ALL
    SELECT r.owner_user_id,'strategy',r.run_id,s.stage,s.units,s.state,r.slot_released,r.created_at
    FROM gmi.strategy_attempts r CROSS JOIN LATERAL (VALUES
        ('synthesis',r.synthesis_state,r.synthesis_reserved,r.synthesis_spent),
        ('review',r.review_state,r.review_reserved,r.review_spent)
    ) s(stage,state,units,spent)
    WHERE s.state IN ('reserved','dispatched') AND s.spent IS NULL
"""

INVENTORY_SELECT = f"""
WITH model_stages AS ({MODEL_OPERATIONS}), items AS MATERIALIZED (
    SELECT 'openai'::text AS provider,m.kind,m.operation_id,m.stage,m.owner_user_id,l.attempt_id,
        COALESCE(m.reserved_at,l.bound_at) AS observed_from,
        CASE WHEN m.reserved_at IS NOT NULL THEN 'reservation'
             WHEN l.bound_at IS NOT NULL THEN 'product_binding' ELSE 'unknown' END AS date_basis,
        m.units,f.case_id,m.ended,
        CASE WHEN f.reason IS NOT NULL THEN f.reason
             WHEN NOT m.ended THEN 'operation_active'
             WHEN m.state='reserved' THEN 'dispatch_evidence_needed'
             ELSE 'model_usage_needed' END AS reason,
        CASE WHEN f.state='manual' THEN f.due_at WHEN f.state='overdue' THEN f.escalated_at+interval '168 hours'
             WHEN f.state='financial_exception' THEN f.review_due_at END AS review_at
    FROM model_stages m
    LEFT JOIN gmi.daily_product_operations l USING(kind,operation_id,owner_user_id)
    LEFT JOIN gmi.model_followups f USING(kind,operation_id,owner_user_id,stage)
    WHERE m.units>0 AND f.assessed_at IS NULL
      AND (gmi.historical_model_hold(m.kind,m.operation_id,m.stage,m.units)->>'held_units')::bigint=m.units
    UNION ALL
    SELECT 'tavily','web',w.operation_id,
        CASE w.record#>>'{{binding,request,version}}' WHEN 'official-web-search-v1' THEN 'search' ELSE 'extract' END,
        w.owner_user_id,w.attempt_id,(w.record#>>'{{binding,created_at}}')::timestamptz,'reservation',
        (w.record#>>'{{binding,supplier_quote,reserve_usd_nano}}')::bigint,NULL::uuid,j.closed_at IS NOT NULL,
        CASE WHEN money.operation_id IS NOT NULL THEN 'verified_money_unposted'
             WHEN w.record->>'dispatched_at' IS NULL THEN 'dispatch_evidence_needed'
             WHEN proof.operation_id IS NOT NULL AND (
                proof.evidence->>'binding_sha256' IS DISTINCT FROM w.binding_sha256
                OR (proof.evidence->>'charged_credits')::numeric>(w.record#>>'{{binding,supplier_quote,maximum_credits}}')::numeric
                OR (w.record->>'credits' IS NOT NULL AND proof.receipt_sha256 IS DISTINCT FROM w.record#>>'{{credits,evidence_sha256}}'))
                THEN 'source_evidence_conflict'
             WHEN j.closed_at IS NULL AND w.record->>'state'<>'finished' THEN 'operation_active'
             WHEN proof.operation_id IS NULL AND (w.record->>'credits' IS NULL OR
                w.record#>>'{{binding,supplier_quote,budget_accounting}}'='matched-log-full-reservation-v1') THEN 'source_log_needed'
             WHEN w.record#>>'{{binding,supplier_quote,budget_accounting}}'='matched-log-full-reservation-v1'
                AND j.closed_at IS NOT NULL THEN 'source_assessment_needed'
             WHEN w.record#>>'{{binding,supplier_quote,budget_accounting}}'='matched-log-full-reservation-v1' THEN 'operation_active'
             ELSE 'source_invoice_needed' END,NULL::timestamptz
    FROM gmi.official_web_collection_records w
    LEFT JOIN gmi.product_jobs j ON (j.owner_user_id,j.request_id)=(w.owner_user_id,w.attempt_id)
    LEFT JOIN gmi.official_web_money_receipts money ON (money.owner_user_id,money.operation_id)=(w.owner_user_id,w.operation_id)
    LEFT JOIN gmi.administration_web_log_evidence proof ON proof.operation_id=w.operation_id
    WHERE w.record->>'state'<>'released' AND w.record->>'money' IS NULL
      AND w.record->>'budget_assessment' IS NULL AND (w.record#>>'{{binding,supplier_quote,reserve_usd_nano}}')::bigint>0
), owner_items AS (
    SELECT owner_user_id,sum(units) AS subtotal FROM items GROUP BY owner_user_id
), balances AS (
    SELECT r.max_held_units AS cap,c.held_units AS held,NOT EXISTS(
        SELECT 1 FROM owner_items i FULL JOIN gmi.research_cost_owners o USING(owner_user_id)
        WHERE o.owner_user_id IS NULL OR o.held_units IS DISTINCT FROM coalesce(i.subtotal,0)
    ) AS owners_balanced
    FROM gmi.research_cost_control c JOIN gmi.model_risk_control r USING(singleton)
    WHERE c.singleton=1
), totals AS (
    SELECT count(*) AS n,coalesce(sum(units),0) AS total,min(observed_from) AS oldest_observed,
        count(*) FILTER (WHERE date_basis='unknown') AS undated,
        count(*) FILTER (WHERE date_basis='product_binding') AS proxy_dates FROM items
), picked AS (
    SELECT i.* FROM items i
    WHERE p_kind IS NULL OR (i.kind,i.operation_id,i.stage)>(p_kind,p_operation,p_stage)
    ORDER BY i.kind,i.operation_id,i.stage LIMIT 21
), page AS (
    SELECT * FROM picked ORDER BY kind,operation_id,stage LIMIT 20
)
SELECT jsonb_build_object('observed_at',statement_timestamp(),'cap',b.cap,'held',b.held,
    'available',greatest(b.cap-b.held,0),'count',t.n,'item_total',t.total,
    'balanced',t.total=b.held AND b.owners_balanced,'oldest_observed',t.oldest_observed,
    'undated',t.undated,'proxy_dates',t.proxy_dates,
    'items',coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY kind,operation_id,stage) FROM page p),'[]'::jsonb),
    'has_more',(SELECT count(*)>20 FROM picked))
"""

INVENTORY_FROM = " FROM balances b CROSS JOIN totals t"
INVENTORY = INVENTORY_SELECT + INVENTORY_FROM
# Fix a finite upper key for a review, independent of page size and later arrivals.
REVIEW_INVENTORY = (
    INVENTORY_SELECT
    + """
 || jsonb_build_object('last_key',(SELECT jsonb_build_object(
    'kind',kind,'operation_id',operation_id,'stage',stage)
    FROM items ORDER BY kind DESC,operation_id DESC,stage DESC LIMIT 1))
"""
    + INVENTORY_FROM
)

READ = f"""
CREATE FUNCTION gmi.read_administration_risk_inventory(p_actor uuid,p_kind text,p_operation uuid,p_stage text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $inventory$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF num_nonnulls(p_kind,p_operation,p_stage) NOT IN (0,3)
       OR p_kind NOT IN ('research','news','strategy','translation','web')
       OR p_stage NOT IN ('extraction','synthesis','review','translation','search','extract')
       OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Invalid risk inventory cursor.'; END IF;
    SELECT q.snapshot INTO STRICT result FROM ({INVENTORY}) AS q(snapshot);
    RETURN result;
END $inventory$;
"""  # Frozen predecessor.


# Do not join attempts, contacts, responses or ballots. A single reserve posting
# owns the original amount. A matching assessment reclassifies that same row.
_EVALUATION = """
WITH evaluation_open AS MATERIALIZED (
    SELECT r.owner_id AS owner_user_id,h.account_day,p.held_change AS units,
        a.operation IS NOT NULL AS assessed,
        ('ea17'||substr(encode(sha256(convert_to('risk-page-v1/'||h.operation::text,
            'UTF8')),'hex'),1,28))::uuid AS cursor_id,
        p.account_day=h.account_day AND p.spent_change=0 AND p.held_change>0 AND
            NOT EXISTS (SELECT FROM gmi.evaluation_postings z
                        WHERE z.operation=h.operation AND z.reason<>'reserve') AS valid
    FROM gmi.evaluation_holds h
    JOIN gmi.evaluation_positions v ON v.operation=h.operation
    JOIN gmi.evaluation_tickets t ON t.ticket=v.ticket
    JOIN gmi.evaluation_rosters r ON r.study=t.study
    LEFT JOIN gmi.evaluation_postings p ON p.operation=h.operation AND p.reason='reserve'
    LEFT JOIN gmi.evaluation_panel_assessments a ON a.operation=h.operation
        AND a.owner_id=r.owner_id AND a.account_day=h.account_day AND a.units=p.held_change
    WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x WHERE x.operation=h.operation)
), evaluation_days AS (
    SELECT owner_user_id,account_day,
        coalesce(sum(units) FILTER (WHERE assessed),0) AS protected,
        coalesce(sum(units) FILTER (WHERE NOT assessed),0) AS held
    FROM evaluation_open GROUP BY owner_user_id,account_day
), evaluation_totals AS (
    SELECT coalesce(sum(units),0) AS protected FROM gmi.evaluation_panel_assessments
), model_stages AS ("""

_ROWS = """
    UNION ALL
    SELECT 'openai','evaluation',cursor_id,'reservation',owner_user_id,NULL::uuid,
        account_day::timestamp AT TIME ZONE 'UTC','account_day',units,NULL::uuid,NULL::boolean,
        CASE WHEN assessed THEN 'evaluation_assessed' ELSE 'evaluation_held' END,NULL::timestamptz
    FROM evaluation_open WHERE valid
), owner_items AS (
    SELECT owner_user_id,coalesce(sum(units) FILTER (WHERE reason<>'evaluation_assessed'),0) AS subtotal,
        coalesce(sum(units) FILTER (WHERE reason='evaluation_assessed'),0) AS protected
    FROM items GROUP BY owner_user_id"""

# Reconcile all assessed balances once, including owners without open items.
# Evaluation protection is a subset, never added again to the assessed sum.
_BALANCED = """
            OR o.assessed_units<i.protected
    ) AND c.assessed_units=(
        SELECT coalesce(sum(a.assessed_units),0) FROM gmi.research_cost_owners a
    ) AND c.assessed_units>=e.protected AND NOT EXISTS (
        SELECT FROM evaluation_open WHERE valid IS DISTINCT FROM true
    ) AND NOT EXISTS (
        SELECT FROM evaluation_days g LEFT JOIN gmi.daily_product_days d
            ON d.owner_user_id=g.owner_user_id AND d.day=g.account_day
        WHERE d.day IS NULL OR coalesce((d.usage->>'held_units')::bigint,0)<g.held
            OR coalesce((d.usage->>'assessed_units')::bigint,0)<g.protected
    ) AS owners_balanced,e.protected
    FROM gmi.research_cost_control c JOIN gmi.model_risk_control r USING(singleton)
    CROSS JOIN evaluation_totals e"""


def _with_evaluations(query: str) -> str:
    for old, new in (
        ("WITH model_stages AS (", _EVALUATION),
        (
            "), owner_items AS (\n    SELECT owner_user_id,sum(units) AS subtotal FROM items GROUP BY owner_user_id",
            _ROWS,
        ),
        (
            ") AS owners_balanced\n    FROM gmi.research_cost_control c JOIN gmi.model_risk_control r USING(singleton)",
            _BALANCED,
        ),
        (
            "coalesce(sum(units),0) AS total,",
            """coalesce(sum(units) FILTER (WHERE reason<>'evaluation_assessed'),0) AS total,
        coalesce(sum(units) FILTER (WHERE reason='evaluation_assessed'),0) AS protected,""",
        ),
        (
            "'available',greatest(b.cap-b.held,0)",
            "'evaluation_assessed',b.protected,'available',greatest(b.cap-b.held-b.protected,0)",
        ),
        ("t.total=b.held AND", "t.total=b.held AND t.protected=b.protected AND"),
    ):
        query = replace_once(query, old, new)
    return query


INVENTORY_172 = _with_evaluations(INVENTORY)
REVIEW_INVENTORY_172 = _with_evaluations(REVIEW_INVENTORY)
READ_172 = successor(
    READ,
    (
        (INVENTORY, INVENTORY_172),
        ("'translation','web')", "'translation','web','evaluation')"),
        (
            "'search','extract')",
            """'search','extract','reservation')
       OR (p_kind='evaluation') IS DISTINCT FROM (p_stage='reservation')
       OR (p_kind='evaluation' AND left(p_operation::text,4)<>'ea17')""",
        ),
    ),
)
