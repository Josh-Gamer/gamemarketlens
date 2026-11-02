"""Completion capture for mixed C, without renewing execution or publishing.

Closed model operations must retain their exact current source custody and fees.
The predecessor Steam-only completion path and historical migrations are intact.
These are private candidate definitions, not installation or runtime grants.
"""

from game_market_intel.storage.postgresql import (
    commercial_product_compatibility as compatibility,
)
from game_market_intel.storage.postgresql import event_model_records as mixed
from game_market_intel.storage.postgresql import event_model_steam as steam
from game_market_intel.storage.postgresql import news_model_completion as legacy
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL, never caller-selected text.
# ruff: noqa: E501

KNOWN = steam.binding(compatibility.news_binding(legacy.KNOWN))
STEAM_SIGNATURE = "read_completed_event_steam_input_internal(uuid,uuid)"
STEAM = steam.READ
for old, new in (
    (
        "CREATE FUNCTION gmi.read_event_steam_input_internal(p_owner uuid,p_attempt uuid,p_running boolean)",
        "CREATE FUNCTION gmi.read_completed_event_steam_input_internal(p_owner uuid,p_attempt uuid)",
    ),
    (
        "IF p_running IS NULL\n       OR gmi.require_product_job_model_phase",
        "IF gmi.require_product_job_model_phase",
    ),
    (
        """(CASE WHEN p_running THEN
            gmi.require_running_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content)
            ELSE gmi.require_known_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content) END)""",
        "gmi.require_completed_news_binding(p_owner,p_attempt,journal.run_id,journal.binding_content)",
    ),
):
    STEAM = replace_once(STEAM, old, new)

INPUT_SIGNATURE = "read_completed_event_model_input_internal(uuid,uuid)"
INPUT = mixed.READ
for old, new in (
    (
        "CREATE FUNCTION gmi.read_event_model_input_internal(p_owner uuid,p_attempt uuid,p_seconds integer)",
        "CREATE FUNCTION gmi.read_completed_event_model_input_internal(p_owner uuid,p_attempt uuid)",
    ),
    (
        "IF p_owner IS NULL OR p_attempt IS NULL OR p_seconds IS NULL OR p_seconds NOT IN(0,300,630)",
        "IF p_owner IS NULL OR p_attempt IS NULL",
    ),
    (
        """    -- The Steam reader repeats the current known/running binding guard. Running
    -- requires the original model operation, session, fee and stage sequence.
    steam:=convert_from(gmi.read_event_steam_input_internal(p_owner,p_attempt,p_seconds=0),'UTF8')::jsonb;""",
        """    -- Completion requires both closed, settled roles and their exact observations.
    -- This does not re-admit the pair or recover an unknown response.
    steam:=convert_from(gmi.read_completed_event_steam_input_internal(p_owner,p_attempt),'UTF8')::jsonb;""",
    ),
    (
        "OR started>stamp OR deadline<=stamp OR deadline<stamp+make_interval(secs=>p_seconds)",
        "OR started>stamp OR deadline<=stamp",
    ),
):
    INPUT = replace_once(INPUT, old, new)

ROUTER = replace_once(
    legacy.INPUT,
    "\nBEGIN\n",
    """
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
            AND plan->>'version'='automatic-research-plan-v7') THEN
        RETURN gmi.news_binding_canonical(
            convert_from(gmi.read_completed_event_model_input_internal(p_owner,p_attempt),'UTF8')::jsonb->'records',0);
    END IF;
""",
)
CAPTURE = legacy.CAPTURE
for old, new in (
    (
        "DECLARE records bytea; item gmi.news_model_operations%ROWTYPE; state jsonb; observations jsonb; stamp timestamptz;",
        "DECLARE records bytea; item gmi.news_model_operations%ROWTYPE; state jsonb; observations jsonb; stamp timestamptz; input jsonb;",
    ),
    (
        "    records:=gmi.read_completed_news_model_input(p_owner,p_attempt);",
        """    IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
            AND plan->>'version'='automatic-research-plan-v7') THEN
        input:=convert_from(gmi.read_completed_event_model_input_internal(p_owner,p_attempt),'UTF8')::jsonb;
        records:=gmi.news_binding_canonical(input->'records',0);
    ELSE
        records:=gmi.read_completed_news_model_input(p_owner,p_attempt);
    END IF;""",
    ),
    (
        """    SELECT a.state INTO state FROM gmi.daily_product_attempts a WHERE owner_user_id=p_owner AND attempt_id=p_attempt;""",
        """    IF input IS NOT NULL AND (
        item.binding->>'version' IS DISTINCT FROM 'news-model-binding-v2'
        OR item.binding->'scope' IS DISTINCT FROM input->'scope'
        OR item.binding->>'execution_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(input->'scope',0)),'hex')
        OR item.binding->'cost' IS DISTINCT FROM input->'cost'
        OR item.policy IS DISTINCT FROM input->'cost'
        OR item.binding->'authorization_reference' IS DISTINCT FROM input->'authorization_reference')
    THEN RAISE EXCEPTION 'Completed mixed event scope or policy changed.'; END IF;
    SELECT a.state INTO state FROM gmi.daily_product_attempts a WHERE owner_user_id=p_owner AND attempt_id=p_attempt;""",
    ),
    (
        "RETURN jsonb_build_object('version','news-completion-input-v1',",
        """RETURN jsonb_build_object('version',CASE WHEN input IS NULL
        THEN 'news-completion-input-v1' ELSE 'news-completion-input-v2' END,""",
    ),
):
    CAPTURE = replace_once(CAPTURE, old, new)


def definitions() -> tuple[tuple[str, str], ...]:
    """Explicit installer/readback inventory; callers supply no SQL fragments."""
    return (
        (legacy.PROGRESS_SIGNATURE, legacy.PROGRESS),
        (legacy.KNOWN_SIGNATURE, KNOWN),
        (STEAM_SIGNATURE, STEAM),
        (INPUT_SIGNATURE, INPUT),
        (legacy.INPUT_SIGNATURE, ROUTER),
        (legacy.SIGNATURE, CAPTURE),
    )
