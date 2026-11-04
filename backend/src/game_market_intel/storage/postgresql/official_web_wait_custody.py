"""Private recapture for receipt waiting; never a model-admission replacement.

The original readers still require posted money/budget evidence. These separate
helpers retain the full source/identity/custody checks while allowing an unknown
fee only for sealing the bounded accounting handoff. No runtime grants here.
"""

from game_market_intel.storage.postgresql import event_model_records as events
from game_market_intel.storage.postgresql import official_web_model_records as pages
from game_market_intel.storage.postgresql.official_web_wait_origin import source_reader
from game_market_intel.storage.postgresql.private_research_upgrade import successor

# Fixed exact predecessors, never request-selected SQL.
# ruff: noqa: E501

PAGES_SIGNATURE = "read_official_web_wait_input_internal(uuid,uuid)"
PAGES = successor(
    pages.READ,
    (
        (
            "FUNCTION gmi.read_official_web_event_input_internal(p_owner uuid,p_attempt uuid)",
            "FUNCTION gmi.read_official_web_wait_input_internal(p_owner uuid,p_attempt uuid)",
        ),
        (
            """    IF attempt.attempt_id IS NULL
       OR gmi.product_job_official_web_calls_ready(attempt.state) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web event source accounting unavailable.'; END IF;""",
            """    IF attempt.attempt_id IS NULL OR attempt.state->>'closed_at' IS NOT NULL
       OR attempt.state#>>'{execution_budget,official_web_accounting_wait}'
            IS DISTINCT FROM 'official-web-accounting-wait-v1'
       OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records r
            WHERE r.owner_user_id=p_owner AND r.attempt_id=p_attempt
                AND (r.record->>'state' NOT IN('finished','released')
                    OR r.record->>'failure' IN('web_permission','web_request_rejected')))
    THEN RAISE EXCEPTION 'Web wait requires known terminal source custody.'; END IF;
    PERFORM gmi.validate_official_web_product_sources(attempt.state);""",
        ),
    ),
)

INPUT_SIGNATURE = "read_event_accounting_input_internal(uuid,uuid,integer)"
INPUT = successor(
    source_reader(events.READ),
    (
        (
            "FUNCTION gmi.read_event_model_input_internal(p_owner uuid,p_attempt uuid,p_seconds integer)",
            "FUNCTION gmi.read_event_accounting_input_internal(p_owner uuid,p_attempt uuid,p_seconds integer)",
        ),
        (
            "p_seconds IS NULL OR p_seconds NOT IN(0,300,630)",
            "p_seconds IS NULL OR p_seconds<>630",
        ),
        (
            "gmi.read_official_web_event_input_internal(p_owner,p_attempt)",
            "gmi.read_official_web_wait_input_internal(p_owner,p_attempt)",
        ),
        (
            "jsonb_array_length(records) NOT BETWEEN 1 AND 23",
            "jsonb_array_length(records) NOT BETWEEN 0 AND 23",
        ),
        (
            "SELECT jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex'))",
            "SELECT COALESCE(jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex')),'[]'::jsonb)",
        ),
    ),
)

FUNCTIONS = ((PAGES_SIGNATURE, PAGES), (INPUT_SIGNATURE, INPUT))
