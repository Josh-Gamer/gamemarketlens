"""Keep source admission, fresh web registration and saved replay on one policy."""

from collections.abc import Callable

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Exact fragments of the installed predecessor definitions.
# ruff: noqa: E501

MODE = "selected-game-official-sites-v2"
POLICY_PATH = "execution.plan#>'{policy,official_web,host_sources}'"


def reservations(previous: str) -> str:
    keys = "'provider_permission','page_permission','search_quote','extract_quote','accounting_wait'"
    return replace_once(
        previous,
        f"p_web-ARRAY[{keys}]<>'{{}}'::jsonb",
        f"p_web-ARRAY[{keys},'host_sources']<>'{{}}'::jsonb\n"
        f"       OR (p_web ? 'host_sources' AND p_web->'host_sources' IS DISTINCT FROM to_jsonb('{MODE}'::text))",
    )


def source_ready(previous: str) -> str:
    # The enclosing source path has already checked the run, selected manifest,
    # current session, actual provider grant, use rights and remaining quota.
    # The additional fields are opt-in to the same owner's live product plan.
    original = """RETURN jsonb_build_object('outcome','source_ready',
            'wikidata_entity_response_bytes',1572864); END IF;"""
    selected = f"""IF p_stream IN ('igdb','steam_store')
           AND NOT COALESCE(manifest.scope#>'{{edition_base,inherited_streams}}' ? p_stream,false)
           AND EXISTS (
            SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
            JOIN gmi.automatic_research_plans e USING(owner_user_id,attempt_id)
            JOIN gmi.product_jobs j ON j.owner_user_id=o.owner_user_id AND j.request_id=o.attempt_id
            CROSS JOIN LATERAL (SELECT convert_from(j.command_content,'UTF8')::jsonb AS value) command
            JOIN gmi.uniform_research_control c ON c.singleton=1 AND c.enabled AND c.revision=e.policy_revision
            JOIN gmi.uniform_research_policies p ON p.revision=c.revision
            WHERE o.kind='research' AND o.operation_id=p_run AND o.owner_user_id=p_owner
              AND j.kind='report' AND j.state='processing' AND j.cancellation_requested_at IS NULL
              AND j.session_id=run.session_id AND j.request_sha256=e.request_sha256
              AND j.lease_expires_at>current_time_utc AND j.execution_deadline>current_time_utc
              AND j.command_sha256=encode(sha256(j.command_content),'hex')
              AND command.value#>>'{{command,identity,manifest_id}}'=p_manifest::text
              AND command.value#>'{{command,identity,scope}}'=manifest.scope
              AND (p_stream<>'steam_store' OR command.value->>'steam_projection' IS NULL)
              AND a.state->>'request_sha256'=e.request_sha256 AND a.state->>'closed_at' IS NULL
              AND a.state#>>'{{execution_budget,plan_sha256}}'=e.sha256
              AND e.plan=convert_from(e.content,'UTF8')::jsonb AND e.sha256=encode(sha256(e.content),'hex')
              AND e.plan->>'version'='automatic-research-plan-v7' AND e.plan->'policy'=p.policy
              AND p.policy->>'version'='uniform-research-policy-v9'
              AND p.policy#>>'{{official_web,host_sources}}'='{MODE}'
              AND (p.policy->>'starts_at')::timestamptz<=current_time_utc
              AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>current_time_utc))
        THEN RETURN jsonb_build_object('outcome','source_ready',
            'wikidata_entity_response_bytes',1572864,'official_site_metadata',true); END IF;
        """
    return replace_once(previous, original, selected + original)


def registration(previous: str) -> str:
    return replace_once(
        previous,
        "search:=gmi.derive_official_web_search(decode(input->>'original','hex'),stamp);",
        f"search:=gmi.derive_selected_site_search(decode(input->>'original','hex'),stamp,{POLICY_PATH});",
    )


def saved_input(previous: str) -> str:
    return replace_once(
        previous,
        "discovery:=gmi.derive_official_web_search(decode(input->>'original','hex'),started);",
        f"discovery:=gmi.derive_selected_site_search(decode(input->>'original','hex'),started,{POLICY_PATH});",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "official_web_policy_reservations(jsonb)": reservations,
    "joint_source_command_before_trial(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)": source_ready,
    "require_official_web_registration_internal(uuid,bytea)": registration,
    "read_event_model_input_internal(uuid,uuid,integer)": saved_input,
}
