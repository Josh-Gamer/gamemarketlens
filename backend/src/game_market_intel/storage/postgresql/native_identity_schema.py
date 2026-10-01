"""Native private identities; exact successors preserve historical SQL bodies."""

from game_market_intel.storage.postgresql import private_research_upgrade as prior
from game_market_intel.storage.postgresql.private_research_sources import _PRIVATE

NATIVE_SECURITY_CONTRACT = "gml-security-v4-native"

CONFIGURE = prior.replace_once(
    prior.CONFIGURE_TRIAL,
    "WHERE trial_id=identity AND provider='igdb') THEN",
    "WHERE trial_id=identity AND provider IN ('igdb','wikidata','steam')) THEN",
)

MANIFEST = prior.MANIFEST
for old, new in (
    (
        "'use_versions',trial.use_versions,'retention_until',trial.retention_until,",
        """'use_versions',trial.use_versions,'retention_until',trial.retention_until,
            'canonical_sources',CASE WHEN trial.private_enabled
                THEN '["IGDB","Wikidata","Steam"]'::jsonb ELSE '["IGDB"]'::jsonb END,""",  # noqa: E501
    ),
    (
        """        IF p_document - ARRAY['revision','igdb_id','selected_title']<>'{}'::jsonb
            OR (SELECT count(*) FROM jsonb_object_keys(p_document))<>3 THEN""",  # noqa: E501
        """        IF NOT (
            (p_document - ARRAY['revision','igdb_id','selected_title']='{}'::jsonb
                AND (SELECT count(*) FROM jsonb_object_keys(p_document))=3)
            OR (trial.private_enabled
                AND p_document - ARRAY['revision','canonical_source',
                    'canonical_source_id','selected_title']='{}'::jsonb
                AND (SELECT count(*) FROM jsonb_object_keys(p_document))=4
                AND p_document->>'canonical_source' IN ('Wikidata','Steam'))
        ) THEN""",
    ),
    (
        """           OR manifest.scope->'research_object'->>'canonical_source_id'
                IS DISTINCT FROM p_document->>'igdb_id'
           OR manifest.scope->'research_object'->>'title'""",
        """           OR manifest.scope->'research_object'->>'canonical_source'
                IS DISTINCT FROM (CASE WHEN p_document ? 'igdb_id' THEN 'IGDB'
                    ELSE p_document->>'canonical_source' END)
           OR manifest.scope->'research_object'->>'canonical_source_id'
                IS DISTINCT FROM (CASE WHEN p_document ? 'igdb_id'
                    THEN p_document->>'igdb_id'
                    ELSE p_document->>'canonical_source_id' END)
           OR manifest.scope->'research_object'->>'title'""",
    ),
    (
        """       OR scope->'research_object'->>'canonical_source' IS DISTINCT FROM 'IGDB'
    THEN RAISE EXCEPTION 'Trial identity scope unavailable.'; END IF;""",  # noqa: E501
        """       OR COALESCE(scope->'research_object'->>'canonical_source','') NOT IN
            ('IGDB','Wikidata','Steam')
       OR (scope->'research_object'->>'canonical_source'<>'IGDB'
            AND NOT trial.private_enabled)
    THEN RAISE EXCEPTION 'Trial identity scope unavailable.'; END IF;
    IF scope->'research_object'->>'canonical_source'<>'IGDB' THEN
        IF scope->'research_object'->>'canonical_source'='Wikidata' THEN
            IF COALESCE(scope->'research_object'->>'canonical_source_id','')
                    !~ '^Q[1-9][0-9]{0,19}$'
               OR scope->'research_object'->>'canonical_url' IS DISTINCT FROM
                    'https://www.wikidata.org/wiki/'||
                        (scope->'research_object'->>'canonical_source_id')
            THEN RAISE EXCEPTION 'Native identity unavailable.'; END IF;
        ELSE
            IF COALESCE(scope->'research_object'->>'canonical_source_id','')
                    !~ '^[1-9][0-9]{0,9}$'
            THEN RAISE EXCEPTION 'Native identity unavailable.'; END IF;
            IF (scope->'research_object'->>'canonical_source_id')::bigint>4294967295
               OR scope->'research_object'->>'canonical_url' IS DISTINCT FROM
                    'https://store.steampowered.com/app/'||
                        (scope->'research_object'->>'canonical_source_id')||'/'
            THEN RAISE EXCEPTION 'Native identity unavailable.'; END IF;
        END IF;
        IF (SELECT count(*) FROM jsonb_array_elements(scope->'bindings') b
            WHERE b->>'stream'=CASE
                WHEN scope->'research_object'->>'canonical_source'='Wikidata'
                THEN 'wikidata' ELSE 'steam_store' END
              AND b->>'provider_id'=scope->'research_object'->>'canonical_source_id'
              AND b->>'method'=CASE
                WHEN scope->'research_object'->>'canonical_source'='Wikidata'
                THEN 'canonical_wikidata' ELSE 'canonical_steam' END
              AND b->>'game_type'='base_game')<>1
        THEN RAISE EXCEPTION 'Native identity binding unavailable.'; END IF;
    END IF;""",
    ),
):
    MANIFEST = prior.replace_once(MANIFEST, old, new)

DISCOVERY = prior.DISCOVERY
for old, new in (
    (
        "WHERE m.trial_id=p_trial AND m.owner_user_id=p_owner))) FOR SHARE;",
        "WHERE m.trial_id=p_trial AND m.owner_user_id=p_owner))) FOR UPDATE;",
    ),
    (
        """    -- Shared allowance serializes discovery and report dispatches for this account.
    SELECT * INTO allowance FROM gmi.research_trial_sources
        WHERE trial_id=p_trial AND provider='igdb' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery permission unavailable.'; END IF;
    SELECT * INTO run FROM gmi.research_trial_discovery_runs""",  # noqa: E501
        """    -- The trial row serializes discovery; each provider owns its allowance.
    SELECT * INTO run FROM gmi.research_trial_discovery_runs""",
    ),
    (
        """        WHEN p_key LIKE 'wikidata:%' THEN 'wikidata' ELSE 'igdb' END;
    IF provider_name<>'igdb' THEN
        SELECT * INTO allowance FROM gmi.research_trial_sources
            WHERE trial_id=p_trial AND provider=provider_name FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery permission unavailable.'; END IF;
    END IF;""",  # noqa: E501
        """        WHEN p_key LIKE 'wikidata:%' THEN 'wikidata'
        WHEN p_key='steam:store' THEN 'steam' ELSE 'igdb' END;
    SELECT * INTO allowance FROM gmi.research_trial_sources
        WHERE trial_id=p_trial AND provider=provider_name FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery permission unavailable.'; END IF;""",  # noqa: E501
    ),
    (
        "        WHEN 'wikidata:match_enrichment' THEN 1572864 END;",
        """        WHEN 'wikidata:match_enrichment' THEN 1572864
        WHEN 'steam:store' THEN 1048576 END;""",
    ),
):
    DISCOVERY = prior.replace_once(DISCOVERY, old, new)


def source_body(source: str) -> str:
    """Renew private source identity from any verified, retained native binding."""
    old = (
        """        IF EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b
            WHERE (b->>'stream'='igdb' OR NOT ("""  # noqa: E501
        + _PRIVATE
        + """))
            AND NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                WHERE p.run_id=p_run AND p.stream=b->>'stream'
                AND p.completed AND p.response_observed
                AND (p.request_key=CASE p.stream
                    WHEN 'igdb' THEN 'games' WHEN 'wikidata' THEN 'entity'
                    WHEN 'steam_store' THEN 'store' WHEN 'itad' THEN 'info'
                    WHEN 'opencritic' THEN 'detail' ELSE NULL END
                    OR p.stream='steam_reviews')))
        THEN RAISE EXCEPTION 'Joint renewal evidence unavailable.'; END IF;"""
    )
    new = (
        """        IF ("""
        + _PRIVATE
        + """) THEN
            IF NOT EXISTS (
                SELECT 1 FROM gmi.joint_source_permits p
                JOIN LATERAL jsonb_array_elements(manifest.scope->'bindings') b
                    ON p.stream=b->>'stream'
                WHERE p.run_id=p_run AND p.completed AND p.response_observed
                  AND NOT EXISTS(SELECT 1 FROM gmi.private_research_exclusions e
                    WHERE e.run_id=p_run AND e.stream=p.stream)
                  AND (p.request_key=CASE p.stream
                    WHEN 'igdb' THEN 'games' WHEN 'wikidata' THEN 'entity'
                    WHEN 'steam_store' THEN 'store' WHEN 'itad' THEN 'info'
                    WHEN 'opencritic' THEN 'detail' ELSE NULL END
                    OR p.stream='steam_reviews'))
            THEN RAISE EXCEPTION 'Joint renewal evidence unavailable.'; END IF;
        ELSIF EXISTS (SELECT 1 FROM jsonb_array_elements(manifest.scope->'bindings') b
            WHERE NOT EXISTS (SELECT 1 FROM gmi.joint_source_permits p
                WHERE p.run_id=p_run AND p.stream=b->>'stream'
                AND p.completed AND p.response_observed
                AND (p.request_key=CASE p.stream
                    WHEN 'igdb' THEN 'games' WHEN 'wikidata' THEN 'entity'
                    WHEN 'steam_store' THEN 'store' WHEN 'itad' THEN 'info'
                    WHEN 'opencritic' THEN 'detail' ELSE NULL END
                    OR p.stream='steam_reviews')))
        THEN RAISE EXCEPTION 'Joint renewal evidence unavailable.'; END IF;"""
    )
    return prior.replace_once(source, old, new)
