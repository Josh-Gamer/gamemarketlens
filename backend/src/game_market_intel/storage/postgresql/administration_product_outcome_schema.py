"""Uninstalled successor projections for saved partial products.

Historical definitions and journal rows remain immutable. The enclosing migration
must install these bodies, append proven historical corrections, freeze the exact
catalog and verify permissions before any production adoption.
"""

from game_market_intel.storage.postgresql import (
    administration_attention_summary_schema as attention,
)
from game_market_intel.storage.postgresql import (
    administration_incident_schema as incident,
)
from game_market_intel.storage.postgresql import (
    administration_notification_schema as notification,
)
from game_market_intel.storage.postgresql.private_research_upgrade import successor

# Exact PostgreSQL predecessor anchors and bodies are reviewed literally.
# ruff: noqa: E501
# Literal SQL follows saved_reading_outcome's persisted-stage criteria.
# Reconciliation settles money; it cannot retrospectively prove received output.
READING_OUTCOME = """
CASE WHEN count(*) FILTER(WHERE s->>'state' IN ('uncertain','unconfirmed')
    OR s->>'reconciled_at' IS NOT NULL
    OR s->>'late_invocation_observed_at' IS NOT NULL)>0 THEN 'unknown'
    WHEN bool_and(s->>'state' IN ('settled','native_language'))
    THEN 'outputs_received' ELSE 'interrupted' END
"""

PRODUCT = successor(
    incident.PRODUCT,
    (
        (
            "    INTO facts FROM jsonb_array_elements(NEW.state->'stages') s;",
            """    || CASE WHEN NEW.state->>'closed_at' IS NOT NULL
        AND NEW.state->>'original' IS NOT NULL AND NEW.state->>'result' IS NULL
        THEN jsonb_build_object('reading_outcome',"""
            + READING_OUTCOME
            + """) ELSE '{}'::jsonb END
    INTO facts FROM jsonb_array_elements(NEW.state->'stages') s;""",
        ),
        (
            "CASE WHEN exists_already THEN 'product_updated' ELSE 'product_stopped' END,",
            """CASE WHEN exists_already OR facts->>'reading_outcome'='outputs_received'
            THEN 'product_updated' ELSE 'product_stopped' END,""",
        ),
    ),
)

# A received, saved partial report is an outcome, not a new execution failure.
# Keep an independent semantic key: correction cannot be swallowed by an older
# product:original notice, and an administrator sees it only once.
_RECEIVED = """p_facts->>'reading_outcome'='outputs_received'
    AND p_facts->'closed'='true'::jsonb
    AND p_facts->'original_saved'='true'::jsonb
    AND p_facts->'complete_saved'='false'::jsonb
    AND p_facts->'held_units'='0'::jsonb
    AND p_facts->'unknown_stages'='0'::jsonb"""
CUE = successor(
    notification.CUE,
    (
        (
            """WHERE p_event='product_stopped'
    OR (p_event='product_updated' AND p_facts->'closed'='true'::jsonb
        AND p_facts->'complete_saved'='false'::jsonb)""",
            """WHERE (p_event='product_stopped'
    OR (p_event='product_updated' AND p_facts->'closed'='true'::jsonb
        AND p_facts->'complete_saved'='false'::jsonb))
    AND NOT coalesce(("""
            + _RECEIVED
            + """),false)
UNION ALL
SELECT 'product:outputs-received','outcome'
WHERE p_event IN ('product_stopped','product_updated') AND """
            + _RECEIVED,
        ),
        (
            """WHERE p_event='product_updated' AND p_facts->'original_saved'='true'::jsonb
    AND p_facts->'complete_saved'='false'::jsonb""",
            """WHERE p_event='product_updated' AND p_facts->'original_saved'='true'::jsonb
    AND p_facts->'complete_saved'='false'::jsonb
    AND NOT coalesce(("""
            + _RECEIVED
            + """),false)""",
        ),
    ),
)

ATTENTION = successor(
    attention.STATES,
    (
        (
            """    JOIN gmi.administration_incident_events e USING(incident_id)
    WHERE e.event<>'recovery_snapshot'""",
            """    JOIN gmi.administration_incident_events e USING(incident_id)
    LEFT JOIN LATERAL (
        SELECT facts FROM gmi.administration_incident_events latest
        WHERE latest.incident_id=i.incident_id AND latest.source='product'
        ORDER BY latest.revision DESC LIMIT 1
    ) product ON true
    WHERE e.event<>'recovery_snapshot' AND (
        e.source<>'product'
        OR coalesce(product.facts->>'reading_outcome','')<>'outputs_received')""",
        ),
    ),
)

FUNCTIONS = (
    ("project_product_incident()", PRODUCT),
    ("administration_notification_cues(text,jsonb)", CUE),
    ("administration_attention_states(uuid[],timestamp with time zone)", ATTENTION),
)
