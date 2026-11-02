"""Mixed C fee successors: original request, saved evidence and fixed clocks.

Candidate definitions only. No installer, runtime grants, provider transport or
production activation. Legacy plan bindings retain their exact validation path.
"""

from game_market_intel.storage.postgresql import news_model_continuation as continuation
from game_market_intel.storage.postgresql import news_model_cost as fees
from game_market_intel.storage.postgresql import news_model_lifecycle as lifecycle
from game_market_intel.storage.postgresql import news_model_records as records
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed catalog text, never request-controlled SQL.
# ruff: noqa: E501
EVENT_PROMPTS = (
    "c9ac1ccd7702f703fb72a5307a782f2a6f7361c7ae7ddfad547b0d48a556e525",
    "2997f7f80b22ec6300c9694c7ccbe4048dca0c90d2b0eb65b4968792546e3892",
)


def input_router(previous: str, *, running: bool) -> str:
    """Select from persisted plan identity, never a caller-supplied version."""
    seconds = "0" if running else "p_seconds"
    validate = (
        ""
        if running
        else """
        IF p_seconds IS NULL OR p_seconds NOT IN(300,630)
        THEN RAISE EXCEPTION 'News model phase unavailable.'; END IF;"""
    )
    return replace_once(
        previous,
        "\nBEGIN\n",
        f"""
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
            AND plan->>'version'='automatic-research-plan-v7') THEN{validate}
        RETURN gmi.news_binding_canonical(
            convert_from(gmi.read_event_model_input_internal(p_owner,p_attempt,{seconds}),'UTF8')::jsonb->'records',0);
    END IF;
""",
    )


FRESH = input_router(records.REQUIRE, running=False)
RUNNING = input_router(continuation.INPUT, running=True)

# Retain the complete legacy validation, including its exact prompt digests and
# Steam plan clock. A mixed plan can only accept v2; input version is not a switch.
_START = "    records:=gmi.require_news_model_input(p_owner,linked.attempt_id,300);"
_END = "    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;"
_LEGACY = fees.RESERVE.split(_START, 1)[1].split(_END, 1)[0]
_LEGACY = _START + _LEGACY
_MIXED = (
    """
    IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans e WHERE e.owner_user_id=p_owner
        AND e.attempt_id=linked.attempt_id AND e.plan->>'version'='automatic-research-plan-v7') THEN
        input:=convert_from(gmi.read_event_model_input_internal(p_owner,linked.attempt_id,300),'UTF8')::jsonb;
        scope:=input->'scope'; cost:=input->'cost';
        records:=gmi.news_binding_canonical(input->'records',0);
        SELECT * INTO journal FROM gmi.news_collection_runs
            WHERE owner_user_id=p_owner AND attempt_id=linked.attempt_id;
        value:=convert_from(p_binding,'UTF8')::jsonb;
        IF jsonb_typeof(value) IS DISTINCT FROM 'object'
           OR jsonb_typeof(value->'created_at') IS DISTINCT FROM 'string'
        THEN RAISE EXCEPTION 'News fee binding fields unavailable.'; END IF;
        started:=(value->>'created_at')::timestamptz; deadline:=started+interval '270 seconds';
        IF NOT isfinite(started) OR started<journal.updated_at OR started>clock_timestamp()
           OR started<(scope->>'phase_started_at')::timestamptz
           OR EXISTS(SELECT 1 FROM gmi.official_web_collection_records
                WHERE owner_user_id=p_owner AND attempt_id=linked.attempt_id
                    AND (record->>'updated_at')::timestamptz>started)
           OR deadline<=clock_timestamp()
           OR deadline+interval '30 seconds'>(scope->>'phase_deadline_at')::timestamptz
        THEN RAISE EXCEPTION 'News fee binding clock unavailable.'; END IF;
        has_web:=EXISTS(SELECT 1 FROM jsonb_array_elements(input->'records') r
            WHERE r->>'version'='retained-official-web-excerpt-v1');
        expected:=jsonb_build_object('version','news-model-binding-v2','scope',scope,
            'owner_user_id',p_owner,'attempt_id',linked.attempt_id,
            'request_sha256',journal.request_sha256,'operation_id',p_operation,
            'execution_sha256',encode(sha256(gmi.news_binding_canonical(scope,0)),'hex'),
            'authorization_reference',input->'authorization_reference',
            'created_at',gmi.news_binding_time(started),'deadline_at',gmi.news_binding_time(deadline),
            'records_sha256',encode(sha256(records),'hex'),
            'research_prompt_sha256',CASE WHEN has_web THEN
                'c9ac1ccd7702f703fb72a5307a782f2a6f7361c7ae7ddfad547b0d48a556e525'
                ELSE '3ca72f9f5599d533ffcf731af2e6e49469eb0cbaba11a204343dd22449e43bb3' END,
            'review_prompt_sha256',CASE WHEN has_web THEN
                '2997f7f80b22ec6300c9694c7ccbe4048dca0c90d2b0eb65b4968792546e3892'
                ELSE '8ff2d1157373af45406b42ea2979ed372b50b6d8b6d35be25f7062fd4a7d0087' END,
            'cost',cost);
        IF value IS DISTINCT FROM expected
        THEN RAISE EXCEPTION 'News fee binding differs from saved authority.'; END IF;
    ELSE
"""
    + _LEGACY
    + """    END IF;
"""
)


def reserve(previous: str) -> str:
    """Extend the installed predecessor without replacing unrelated guards."""
    if "news-model-binding-v2" in previous:
        raise ValueError("Mixed event reservation already installed.")
    return replace_once(
        replace_once(
            previous,
            "    value jsonb; expected jsonb; plan jsonb; records bytea; cost jsonb;",
            "    value jsonb; expected jsonb; plan jsonb; records bytea; cost jsonb; input jsonb; scope jsonb; has_web boolean;",
        ),
        _LEGACY,
        _MIXED,
    )


RESERVE = reserve(fees.RESERVE)


# Completion/closure still uses the unchanged bound-completion path. Fresh
# dispatch must independently re-read scope as well as text: unchanged excerpts
# do not authorize a changed checkpoint, source journal, owner or deadline.
def command(previous: str) -> str:
    """Keep the installed single-capture optimization and its execution checks."""
    if "news-model-binding-v2" in previous:
        raise ValueError("Mixed event command already installed.")
    return replace_once(
        replace_once(
            previous,
            "    charge jsonb; records bytea; state_value text; reserve_value bigint; spent_value bigint;",
            "    charge jsonb; records bytea; state_value text; reserve_value bigint; spent_value bigint; input jsonb;",
        ),
        "        records:=gmi.read_running_news_model_input(p_owner,item.attempt_id);",
        """        IF item.binding->>'version'='news-model-binding-v2' THEN
            input:=convert_from(gmi.read_event_model_input_internal(p_owner,item.attempt_id,0),'UTF8')::jsonb;
            IF item.binding->'scope' IS DISTINCT FROM input->'scope'
               OR item.binding->'cost' IS DISTINCT FROM input->'cost'
               OR item.binding->'authorization_reference' IS DISTINCT FROM input->'authorization_reference'
               OR item.binding->>'execution_sha256' IS DISTINCT FROM
                    encode(sha256(gmi.news_binding_canonical(input->'scope',0)),'hex')
            THEN RAISE EXCEPTION 'News model saved scope changed.'; END IF;
            records:=gmi.news_binding_canonical(input->'records',0);
        ELSE
            records:=gmi.read_running_news_model_input(p_owner,item.attempt_id);
        END IF;""",
    )


COMMAND = command(lifecycle.COMMAND)
