"""Private partial-source execution; exclusions preserve every charged permit."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

TABLE = "private_research_exclusions"
DDL = """
CREATE TABLE gmi.private_research_exclusions (
    run_id uuid NOT NULL REFERENCES gmi.joint_runs(run_id) ON DELETE RESTRICT,
    stream text NOT NULL CHECK(stream IN (
        'igdb','wikidata','steam_store','steam_reviews','opencritic','itad')),
    reason text NOT NULL CHECK(reason IN (
        'identity_conflict','binding_unverified','provider_permission','provider_quota',
        'not_requested','binding_absent','use_not_admitted','not_configured','timeout',
        'upstream_unavailable','invalid_upstream_response','no_data','age_gate',
        'transient_rate_limit','identity_only')),
    excluded_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(excluded_at)),
    PRIMARY KEY(run_id,stream)
);
"""  # noqa: E501

_PRIVATE = """EXISTS(SELECT 1 FROM gmi.research_trial_manifests pm
                WHERE pm.manifest_id=p_manifest
                    AND gmi.private_research_member(p_owner,pm.trial_id))"""


def source_body(source: str) -> str:
    """Adapt only the reviewed predecessor function; callers cannot select a role."""
    source = replace_once(
        source,
        "'admit','source','renew','model','publish','permit',",
        "'admit','source','renew','model','publish','permit','exclude',",
    )
    source = replace_once(
        source,
        "    IF p_action='renew' THEN",
        """    IF p_action='exclude' THEN
        IF NOT ("""
        + _PRIVATE
        + """) OR p_stream IS NULL OR p_key IS NULL
           OR NOT (manifest.scope->'requested_streams' ? p_stream)
           OR EXISTS(SELECT 1 FROM gmi.joint_source_permits
                WHERE run_id=p_run AND stream=p_stream AND NOT completed)
        THEN RAISE EXCEPTION 'Private source exclusion unavailable.'; END IF;
        INSERT INTO gmi.private_research_exclusions(run_id,stream,reason)
            VALUES(p_run,p_stream,p_key);
        RETURN jsonb_build_object('outcome','excluded');
    END IF;
    IF p_action='renew' THEN""",
    )
    source = replace_once(
        source,
        """        IF EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b
            WHERE NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits p""",  # noqa: E501
        """        IF EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b
            WHERE (b->>'stream'='igdb' OR NOT ("""  # noqa: E501
        + _PRIVATE
        + """))
            AND NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits p""",
    )
    source = replace_once(
        source,
        "(NOT p.completed OR g.revoked OR g.ends_at<=current_time_utc)",
        """(NOT p.completed OR ((g.revoked OR g.ends_at<=current_time_utc)
                        AND NOT EXISTS(SELECT 1 FROM gmi.private_research_exclusions e
                            WHERE e.run_id=p_run AND e.stream=p.stream)))""",
    )
    source = replace_once(
        source,
        """WHERE p.run_id=p_run AND p.stream=u->>'stream'))""",
        """WHERE p.run_id=p_run AND p.stream=u->>'stream'
                            AND NOT EXISTS(SELECT 1 FROM gmi.private_research_exclusions e
                                WHERE e.run_id=p_run AND e.stream=p.stream)))""",  # noqa: E501
    )
    return replace_once(
        source,
        "    IF manifest.revoked OR NOT "
        "(manifest.scope->'requested_streams' ? p_stream)",
        """    IF EXISTS(SELECT 1 FROM gmi.private_research_exclusions e
            WHERE e.run_id=p_run AND e.stream=p_stream)
       OR manifest.revoked OR NOT (manifest.scope->'requested_streams' ? p_stream)""",
    )
