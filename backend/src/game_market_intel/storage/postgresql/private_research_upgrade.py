"""Auditable literal successor bodies; frozen predecessor SQL stays unchanged."""

from game_market_intel.storage.postgresql import research_trial_schema as trial
from game_market_intel.storage.postgresql.research_trial_discovery_schema import (
    DISCOVERY_COMMAND,
)
from game_market_intel.storage.postgresql.research_trial_sources_schema import (
    JOINT_COMMAND,
    MANIFEST_COMMAND,
)


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Private research predecessor is ambiguous.")
    return source.replace(old, new, 1)


def successor(source: str, replacements: tuple[tuple[str, str], ...]) -> str:
    result = replace_once(source, "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ")
    for old, new in replacements:
        result = replace_once(result, old, new)
    return result


_OWNER_SELECT = "WHERE trial_id=p_trial AND owner_user_id=p_owner"
_MEMBER_SELECT = """WHERE trial_id=p_trial AND (
            (NOT private_enabled AND owner_user_id=p_owner)
            OR (private_enabled AND EXISTS(SELECT 1 FROM gmi.private_research_members m
                WHERE m.trial_id=p_trial AND m.owner_user_id=p_owner)))"""

WINDOW_COMMAND = successor(
    trial.WINDOW_COMMAND,
    (
        (_OWNER_SELECT, _MEMBER_SELECT),
        (
            "    IF trial.starts_at IS NULL AND p_action='start' THEN",
            """    IF trial.private_enabled THEN
        IF NOT gmi.private_research_member(p_owner,p_trial) THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
        IF p_action='revision' THEN
            UPDATE gmi.research_trials SET next_revision=next_revision+1 WHERE trial_id=p_trial;
            RETURN jsonb_build_object('outcome','allocated','revision',trial.next_revision);
        END IF;
        activated:=clock_timestamp();
        RETURN jsonb_build_object('outcome','available','window',jsonb_build_object(
            'version','private-research-v2','trial_id',p_trial,'owner_user_id',p_owner,
            'spend_policy','unlimited_total','starts_at',activated,
            'ends_at',activated+interval '24 hours','retention_until',NULL,'closed',false));
    ELSIF trial.starts_at IS NULL AND p_action='start' THEN""",  # noqa: E501
        ),
    ),
)

COST_COMMAND = successor(
    trial.COST_COMMAND,
    (
        (
            """WHERE t.owner_user_id=p_owner AND NOT t.closed
                AND t.starts_at<=clock_timestamp() AND clock_timestamp()<t.ends_at)""",
            """WHERE (NOT t.private_enabled AND t.owner_user_id=p_owner AND NOT t.closed
                AND t.starts_at<=clock_timestamp() AND clock_timestamp()<t.ends_at)
                OR gmi.private_research_member(p_owner,t.trial_id))""",
        ),
    ),
)

CONFIGURE_TRIAL = successor(
    trial.CONFIGURE,
    (
        (
            """        RETURN jsonb_build_object('outcome','closed');
    END IF;""",
            """        UPDATE gmi.research_cost_owners a SET eligible=false,
            limit_units=greatest(COALESCE(m.prior_limit,0),a.spent_units+a.held_units)
            FROM gmi.private_research_members m
            WHERE m.trial_id=identity AND a.owner_user_id=m.owner_user_id;
        UPDATE gmi.private_research_members SET enabled=false,updated_at=clock_timestamp()
            WHERE trial_id=identity;
        UPDATE gmi.joint_source_grants SET revoked=true WHERE window_reference IN (
            SELECT manifest_id FROM gmi.research_trial_manifests WHERE trial_id=identity);
        RETURN jsonb_build_object('outcome','closed');
    END IF;""",  # noqa: E501
        ),
    ),
)

DISCOVERY = successor(
    DISCOVERY_COMMAND,
    (
        (_OWNER_SELECT, _MEMBER_SELECT),
        (
            "    IF FOUND AND (run.trial_id IS DISTINCT FROM p_trial",
            """    IF FOUND AND (run.owner_user_id IS DISTINCT FROM p_owner
        OR run.trial_id IS DISTINCT FROM p_trial""",
        ),
        (
            """        IF trial.closed OR trial.starts_at IS NULL
           OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at""",
            """        IF (trial.private_enabled AND NOT gmi.private_research_member(p_owner,p_trial))
           OR (NOT trial.private_enabled AND (trial.closed OR trial.starts_at IS NULL
           OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at))""",  # noqa: E501
        ),
        (
            """            operation_id,trial_id,session_id,credential_digest)
        VALUES(p_operation,p_trial,""",
            """            operation_id,trial_id,owner_user_id,session_id,credential_digest)
        VALUES(p_operation,p_trial,p_owner,""",  # noqa: E501
        ),
        (
            "        WHEN p_key LIKE 'opencritic:%' THEN 'opencritic' ELSE 'igdb' END;",
            """        WHEN p_key LIKE 'opencritic:%' THEN 'opencritic'
        WHEN p_key LIKE 'wikidata:%' THEN 'wikidata' ELSE 'igdb' END;""",
        ),
        (
            "        WHEN 'opencritic:detail' THEN 262144 END;",
            """        WHEN 'opencritic:detail' THEN 262144
        WHEN 'wikidata:search' THEN 131072
        WHEN 'wikidata:match_enrichment' THEN 1572864 END;""",
        ),
    ),
)

MANIFEST = successor(
    MANIFEST_COMMAND,
    (
        (_OWNER_SELECT, _MEMBER_SELECT),
        (
            "IF NOT FOUND OR manifest.expires_at<=clock_timestamp()",
            "IF NOT FOUND OR (NOT trial.private_enabled "
            "AND manifest.expires_at<=clock_timestamp())",
        ),
        (
            "        RETURN jsonb_build_object('outcome','available','manifest',",
            """        IF trial.private_enabled THEN
            UPDATE gmi.joint_source_grants
                SET starts_at=trial.starts_at,ends_at=trial.ends_at
                WHERE window_reference=manifest.manifest_id
                    AND owner_user_id=p_owner AND NOT revoked;
        END IF;
        RETURN jsonb_build_object('outcome','available',
            'private_access',trial.private_enabled,'manifest',""",
        ),
        (
            """    IF NOT FOUND OR trial.closed OR trial.starts_at IS NULL
       OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at THEN
        RETURN jsonb_build_object('outcome','unavailable'); END IF;""",
            """    IF trial.trial_id IS NULL OR trial.closed THEN
        RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF trial.private_enabled THEN
        IF NOT gmi.private_research_member(p_owner,p_trial) THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
        -- Local receipt only: historical trial timestamps are never rewritten.
        trial.starts_at:=clock_timestamp();
        trial.ends_at:=trial.starts_at+interval '24 hours';
        trial.retention_until:=NULL;
        trial.use_versions:=trial.private_use_versions;
    ELSIF trial.starts_at IS NULL OR clock_timestamp()<trial.starts_at
       OR clock_timestamp()>=trial.ends_at THEN
        RETURN jsonb_build_object('outcome','unavailable'); END IF;""",
        ),
        (
            """    FOR source IN SELECT * FROM gmi.research_trial_sources WHERE trial_id=p_trial LOOP
        INSERT INTO gmi.joint_source_grants VALUES(""",  # noqa: E501
            """    FOR source IN SELECT * FROM gmi.research_trial_sources WHERE trial_id=p_trial LOOP
        IF trial.private_enabled THEN
            source.permission_snapshot:=jsonb_set(
                jsonb_set(source.permission_snapshot,'{use_versions}',
                    (SELECT jsonb_object_agg(v->>'stream',v->>'version')
                     FROM jsonb_array_elements(trial.use_versions) v
                     WHERE source.permission_snapshot->'use_versions' ? (v->>'stream'))),
                '{approval_reference}',to_jsonb('private-research-v2'::text));
        END IF;
        INSERT INTO gmi.joint_source_grants VALUES(""",  # noqa: E501
        ),
    ),
)

JOINT = successor(
    JOINT_COMMAND,
    (
        (
            "    IF trial.owner_user_id IS DISTINCT FROM p_owner "
            "OR p_owner IS DISTINCT FROM",
            """    IF (NOT trial.private_enabled AND trial.owner_user_id IS DISTINCT FROM p_owner)
       OR NOT EXISTS(SELECT 1 FROM gmi.joint_identity_manifests
            WHERE manifest_id=p_manifest AND owner_user_id=p_owner)
       OR p_owner IS DISTINCT FROM""",  # noqa: E501
        ),
        (
            """    IF p_action NOT IN ('observe','finish','close') AND NOT is_cleanup
       AND (trial.closed OR trial.starts_at IS NULL""",
            """    IF trial.private_enabled THEN
        IF p_action NOT IN ('observe','finish','close') AND NOT is_cleanup
           AND NOT gmi.private_research_member(p_owner,trial.trial_id) THEN
            RAISE EXCEPTION 'Private research member unavailable.'; END IF;
        trial.starts_at:=clock_timestamp();
        trial.ends_at:=trial.starts_at+interval '24 hours';
    END IF;
    IF p_action NOT IN ('observe','finish','close') AND NOT is_cleanup
       AND (trial.closed OR trial.starts_at IS NULL""",
        ),
        (
            """        UPDATE gmi.joint_identity_manifests SET expires_at=trial.ends_at
            WHERE manifest_id=p_manifest;""",
            """        UPDATE gmi.joint_identity_manifests SET expires_at=trial.ends_at,
            verified_at=CASE WHEN trial.private_enabled THEN trial.starts_at ELSE verified_at END
            WHERE manifest_id=p_manifest;
        IF trial.private_enabled THEN
            UPDATE gmi.joint_source_grants SET starts_at=trial.starts_at,ends_at=trial.ends_at
                WHERE window_reference=p_manifest AND owner_user_id=p_owner AND NOT revoked;
        END IF;""",  # noqa: E501
        ),
    ),
)
