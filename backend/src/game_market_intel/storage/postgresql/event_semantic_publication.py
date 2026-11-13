"""SC53 completion/publication binding; historical v2 receipts remain readable."""

from collections.abc import Callable

from game_market_intel.storage.postgresql import event_semantic_binding as binding
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact successor definitions, never text supplied by a report or source.
# ruff: noqa: E501


def capture(previous: str) -> str:
    return replace_once(
        previous,
        """item.binding->>'version' IS DISTINCT FROM 'news-model-binding-v2'
        OR item.binding->'scope' IS DISTINCT FROM input->'scope'""",
        """COALESCE(item.binding->>'version','') NOT IN('news-model-binding-v2','news-model-binding-v3')
        OR (item.binding->>'version'='news-model-binding-v3'
            AND item.binding->'subjects' IS DISTINCT FROM input->'subjects')
        OR item.binding->'scope' IS DISTINCT FROM input->'scope'""",
    )


def publish(previous: str) -> str:
    value = replace_once(
        previous,
        """OR artifact->>'schema_version' IS DISTINCT FROM (CASE WHEN EXISTS(
            SELECT 1 FROM jsonb_array_elements(captured->'records') r
            WHERE r->>'version'='retained-official-web-excerpt-v1')
            THEN 'news-event-artifact-v2' ELSE 'news-event-artifact-v1' END)""",
        """OR artifact->>'schema_version' IS DISTINCT FROM (CASE
            WHEN captured#>>'{binding,version}'='news-model-binding-v3' THEN 'news-event-artifact-v3'
            WHEN EXISTS(SELECT 1 FROM jsonb_array_elements(captured->'records') r
                WHERE r->>'version'='retained-official-web-excerpt-v1')
            THEN 'news-event-artifact-v2' ELSE 'news-event-artifact-v1' END)""",
    )
    return replace_once(
        value,
        "       OR artifact->'records' IS DISTINCT FROM captured->'records'",
        """       OR artifact->'subjects' IS DISTINCT FROM captured#>'{binding,subjects}'
       OR (captured#>>'{binding,version}'='news-model-binding-v3' AND (
           artifact#>>'{review,version}' IS DISTINCT FROM 'news-semantic-review-v1'
           OR artifact#>>'{roles,0,version}' IS DISTINCT FROM 'news-agents-v3'
           OR artifact#>>'{roles,1,version}' IS DISTINCT FROM 'news-agents-v3'))
       OR artifact->'records' IS DISTINCT FROM captured->'records'""",
    )


def reference(previous: str) -> str:
    return replace_once(
        previous,
        """OR value->'model' IS DISTINCT FROM model.binding OR model.binding->>'version' IS DISTINCT FROM 'news-model-binding-v2'""",
        """OR value->'model' IS DISTINCT FROM model.binding
       OR COALESCE(model.binding->>'version','') NOT IN('news-model-binding-v2','news-model-binding-v3')
       OR value#>'{artifact,subjects}' IS DISTINCT FROM model.binding->'subjects'
       OR (model.binding->>'version'='news-model-binding-v3' AND (
           value#>>'{artifact,schema_version}' IS DISTINCT FROM 'news-event-artifact-v3'
           OR value#>>'{artifact,review,version}' IS DISTINCT FROM 'news-semantic-review-v1'
           OR value#>>'{artifact,roles,0,version}' IS DISTINCT FROM 'news-agents-v3'
           OR value#>>'{artifact,roles,1,version}' IS DISTINCT FROM 'news-agents-v3'))""",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "read_event_model_input_internal(uuid,uuid,integer)": binding.input_names,
    "read_completed_event_model_input_internal(uuid,uuid)": binding.input_names,
    "reserve_news_models(uuid,uuid,bytea)": binding.reserve,
    "news_model_cost_command(uuid,uuid,text,text,text,bigint)": binding.command,
    "capture_news_model_completion(uuid,uuid)": capture,
    "publish_reviewed_events_internal(uuid,uuid,integer,bytea)": publish,
    "reviewed_event_reference_internal(uuid,uuid,timestamp with time zone)": reference,
}
