"""Exact SC22 permit successors: attach dispatch to a bound source turn.

Legacy unknown-operation exclusions remain until their separate scoped
successor is verified. No permit count, byte bound or completion rule changes.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

DISCOVERY_SIGNATURE = (
    "research_trial_discovery_command(uuid,uuid,uuid,text,uuid,text,integer,boolean)"
)
JOINT_SIGNATURE = (
    "joint_source_command_before_trial("
    "uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
)


def discovery_body(predecessor: str) -> str:
    body = replace_once(
        predecessor,
        "    cleanup:=COALESCE(p_action='permit' AND p_key='revoke',false);",
        """    cleanup:=COALESCE(p_action='permit' AND p_key='revoke',false);
    IF p_action='permit' THEN
        PERFORM gmi.source_dispatch_guard(p_owner,p_operation,
            CASE WHEN p_key LIKE 'itad:%' THEN 'itad'
                WHEN p_key LIKE 'opencritic:%' THEN 'opencritic'
                WHEN p_key LIKE 'wikidata:%' THEN 'wikidata'
                WHEN p_key='steam:store' THEN 'steam' ELSE 'igdb' END,
            'discovery',CASE WHEN p_key='wikidata:alias_search' THEN 'alias'
                WHEN p_key='wikidata:match_enrichment' THEN NULL ELSE 'primary' END,
            cleanup);
    END IF;""",
    )
    body = replace_once(
        body,
        "           OR clock_timestamp()>=run.admitted_at+interval '24 seconds'\n",
        "",
    )
    return replace_once(
        body,
        "    IF NOT cleanup AND clock_timestamp()>=run.admitted_at"
        """+interval '20 seconds' THEN
        IF p_key='wikidata:alias_search'
           OR (p_key='wikidata:match_enrichment' AND EXISTS(
                SELECT 1 FROM gmi.research_trial_discovery
                WHERE operation_id=p_operation
                    AND request_key='wikidata:alias_search' AND completed))
        THEN RETURN jsonb_build_object('outcome','optional_timeout'); END IF;
        RAISE EXCEPTION 'Trial discovery dispatch unavailable.';
    END IF;
""",
        "",
    )


def joint_body(predecessor: str) -> str:
    return replace_once(
        predecessor,
        "    IF p_action='permit' AND p_stream='igdb' AND p_key='revoke' THEN",
        """    IF p_action IN ('source','permit') THEN
        PERFORM gmi.source_dispatch_guard(p_owner,p_run,
            CASE WHEN p_stream IN ('steam_store','steam_reviews')
                THEN 'steam' ELSE p_stream END,'report',p_stream,
            COALESCE(p_action='permit' AND p_stream='igdb' AND p_key='revoke',false));
    END IF;
    IF p_action='permit' AND p_stream='igdb' AND p_key='revoke' THEN""",
    )
