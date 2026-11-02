"""Inactive assessed-budget SQL successor, composed by the SC47 installer.

Legacy journal bodies stay intact. V2 is explicit in the pre-dispatch quote.
The caller must verify Logs before acknowledging credits; SQL binds assessment
to that immutable receipt, full quote, response and original product request.
"""
# Fixed SQL only.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import (
    official_web_collection_values as values,
)
from game_market_intel.storage.postgresql import official_web_money as money
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

DDL = """
LOCK TABLE gmi.official_web_collection_records IN ACCESS EXCLUSIVE MODE;
DO $assessment_install$
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records WHERE record ? 'budget_assessment')
    THEN RAISE EXCEPTION 'Existing assessment requires independent counter reconciliation.'; END IF;
END;
$assessment_install$;
ALTER TABLE gmi.research_cost_control ADD COLUMN assessed_units bigint NOT NULL DEFAULT 0
    CHECK(assessed_units BETWEEN 0 AND 9000000000000000);
ALTER TABLE gmi.research_cost_owners ADD COLUMN assessed_units bigint NOT NULL DEFAULT 0
    CHECK(assessed_units BETWEEN 0 AND 9000000000000000);
ALTER TABLE gmi.research_cost_control ADD CONSTRAINT web_assessed_global_budget
    CHECK(limit_units IS NULL OR spent_units+held_units+assessed_units<=limit_units);
ALTER TABLE gmi.research_cost_owners ADD CONSTRAINT web_assessed_owner_budget
    CHECK(limit_units IS NULL OR spent_units+held_units+assessed_units<=limit_units);
ALTER TABLE gmi.official_web_collection_records DROP CONSTRAINT official_web_collection_records_revision_check;
ALTER TABLE gmi.official_web_collection_records ADD CONSTRAINT official_web_collection_records_revision_check CHECK(revision BETWEEN 1 AND 8);
ALTER TABLE gmi.official_web_collection_events DROP CONSTRAINT official_web_collection_events_revision_check;
ALTER TABLE gmi.official_web_collection_events ADD CONSTRAINT official_web_collection_events_revision_check CHECK(revision BETWEEN 1 AND 8);
ALTER TABLE gmi.official_web_collection_events DROP CONSTRAINT official_web_collection_events_action_check;
ALTER TABLE gmi.official_web_collection_events ADD CONSTRAINT official_web_collection_events_action_check
    CHECK(action IN('register','dispatch','observe','project','fail','release','money','credits','assessment'));
"""

VALIDATE = successor(
    values.VALIDATE,
    (
        (
            "    e jsonb; k text; status integer; expected text;",
            "    e jsonb; k text; status integer; expected text; assessment jsonb:=v->'budget_assessment';",
        ),
        (
            "(SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)",
            "(SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v-'budget_assessment') key)",
        ),
        (
            "       OR v->>'version' IS DISTINCT FROM 'official-web-collection-record-v1'",
            """       OR v->>'version' IS NULL OR v->>'version' NOT IN('official-web-collection-record-v1','official-web-collection-record-v2')
       OR (v->>'version'='official-web-collection-record-v1' AND (q ? 'budget_accounting' OR v ? 'budget_assessment'))
       OR (v->>'version'='official-web-collection-record-v2'
           AND q->>'budget_accounting' IS DISTINCT FROM 'matched-log-full-reservation-v1')""",
        ),
        (
            "    IF v->>'revision' IS DISTINCT FROM n::text",
            """    IF v ? 'budget_assessment' THEN n:=n+1; END IF;
    IF v->>'revision' IS DISTINCT FROM n::text""",
        ),
        (
            "    FOREACH k IN ARRAY ARRAY['money','credits'] LOOP",
            """    IF v ? 'budget_assessment' THEN
        e:=assessment; t:=(e->>'assessed_at')::timestamptz;
        IF jsonb_typeof(e) IS DISTINCT FROM 'object'
           OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(e) key)
              IS DISTINCT FROM ARRAY['assessed_at','assessed_usd_nano','binding_sha256','log_response_sha256',
                'quote_sha256','request_log_sha256','version']
           OR e->>'version' IS DISTINCT FROM 'matched-log-full-reservation-v1'
           OR s IS DISTINCT FROM 'finished' OR dispatched IS NULL OR completed IS NULL
           OR jsonb_typeof(v->'credits') IS DISTINCT FROM 'object'
           OR (v#>>'{credits,charged_credits}')::numeric>(q->>'maximum_credits')::numeric
           OR e->>'binding_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(b,0)),'hex')
           OR e->>'quote_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(q,0)),'hex')
           OR e->>'request_log_sha256' IS DISTINCT FROM v#>>'{credits,evidence_sha256}'
           OR COALESCE(e->>'log_response_sha256','') !~ '^[0-9a-f]{64}$'
           OR jsonb_typeof(e->'assessed_usd_nano') IS DISTINCT FROM 'number'
           OR e->'assessed_usd_nano' IS DISTINCT FROM q->'reserve_usd_nano'
           OR t IS NULL OR NOT isfinite(t) OR t<completed OR t>updated
           OR t<(v#>>'{credits,verified_at}')::timestamptz
           OR v#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
        THEN RAISE EXCEPTION 'Web budget assessment differs from matched usage.'; END IF;
    END IF;
    FOREACH k IN ARRAY ARRAY['money','credits'] LOOP""",
        ),
    ),
)

COMMAND = successor(
    replace_once(money.COMMAND, "CREATE OR REPLACE FUNCTION ", "CREATE FUNCTION "),
    (
        ("p_revision NOT BETWEEN 1 AND 5", "p_revision NOT BETWEEN 1 AND 7"),
        (
            "p_action NOT IN('dispatch','observe','project','fail','release','money','credits')",
            "p_action NOT IN('dispatch','observe','project','fail','release','money','credits','assessment')",
        ),
        (
            "IF p_action IN('release','money') THEN",
            "IF p_action IN('release','money','assessment') THEN",
        ),
        (
            "      WHEN 'credits' THEN",
            """      WHEN 'assessment' THEN
        fields:=fields||ARRAY['budget_assessment'];
        valid:=old->>'state'='finished' AND old->>'money' IS NULL
            AND NOT old ? 'budget_assessment' AND v ? 'budget_assessment'
            AND NOT EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m
                WHERE m.owner_user_id=p_owner AND m.operation_id=p_operation);
      WHEN 'credits' THEN""",
        ),
    ),
)

FUNCTIONS = (VALIDATE, COMMAND)
