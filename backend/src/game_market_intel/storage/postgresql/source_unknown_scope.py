"""Provider-scoped exclusion without changing old evidence or source occupations.

A logical parent is not dispatch permission. Legacy failed/open parents retain
their protection for providers they actually touched; fenced, fully observed
provider turns do not poison another provider in the same partial parent.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

SIGNATURE = "source_provider_unknown(uuid,text,uuid)"
JOINT_SIGNATURE = (
    "joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
)
HELPER = """
CREATE FUNCTION gmi.source_provider_unknown(
    p_trial uuid,p_provider text,p_operation uuid
) RETURNS boolean LANGUAGE sql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $source_unknown$
    SELECT EXISTS(
        SELECT 1 FROM gmi.research_trial_discovery d
        WHERE d.trial_id=p_trial AND d.provider=p_provider AND NOT d.completed
    ) OR EXISTS(
        SELECT 1 FROM gmi.research_trial_discovery_runs r
        WHERE r.trial_id=p_trial AND r.operation_id<>p_operation
            AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id)
            AND EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                WHERE d.operation_id=r.operation_id AND d.provider=p_provider)
            AND (
                NOT EXISTS(SELECT 1 FROM gmi.source_turns s
                    WHERE s.operation_id=r.operation_id AND s.provider=p_provider
                        AND s.state IN ('finished','cancelled','expired'))
                OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                    WHERE d.operation_id=r.operation_id AND d.provider=p_provider
                        AND NOT d.response_observed)
                OR (p_provider='igdb'
                    AND EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                        WHERE d.operation_id=r.operation_id AND d.request_key='token')
                    AND NOT EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                        WHERE d.operation_id=r.operation_id AND d.request_key='revoke'
                            AND d.completed AND d.response_observed))
            )
    ) OR EXISTS(
        SELECT 1 FROM gmi.joint_source_permits p
        JOIN gmi.joint_source_grants g USING(grant_id)
        JOIN gmi.research_trial_manifests m ON m.manifest_id=g.window_reference
        WHERE m.trial_id=p_trial AND g.provider=p_provider AND NOT p.completed
    );
$source_unknown$;
"""

_BEGIN_UNKNOWN = """        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs r
            WHERE r.trial_id=p_trial AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id))
           OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
                JOIN gmi.joint_source_grants g USING(grant_id)
                WHERE g.window_reference IN (SELECT manifest_id
                    FROM gmi.research_trial_manifests WHERE trial_id=p_trial)
                AND NOT p.completed)
        THEN RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;
"""

_JOINT_UNKNOWN = """        IF NOT is_cleanup AND (
            EXISTS(SELECT 1 FROM gmi.research_trial_discovery d
                WHERE d.trial_id=trial.trial_id AND d.provider=provider_name
                AND NOT d.completed)
            OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs d
                WHERE d.trial_id=trial.trial_id AND
                    (NOT d.closed OR (d.failed AND NOT EXISTS(
                        SELECT 1 FROM gmi.discovery_recovery_receipts x
                        WHERE x.operation_id=d.operation_id))))
            OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
                JOIN gmi.joint_source_grants g USING(grant_id)
                WHERE g.window_reference IN (SELECT manifest_id
                    FROM gmi.research_trial_manifests WHERE trial_id=trial.trial_id)
                AND g.provider=provider_name AND NOT p.completed)) THEN
            RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;"""


def discovery_body(predecessor: str) -> str:
    body = replace_once(
        predecessor,
        _BEGIN_UNKNOWN,
        "        -- Parent admission has no supplier dispatch authority.\n",
    )
    body = replace_once(
        body,
        "WHERE operation_id=p_operation AND (request_key=p_key OR NOT completed))",
        """WHERE operation_id=p_operation AND (request_key=p_key
                OR (provider=provider_name AND NOT completed)))""",
    )
    return replace_once(
        body,
        "    IF allowance.requests_occupied>=allowance.request_limit",
        """    IF NOT cleanup
       AND gmi.source_provider_unknown(p_trial,provider_name,p_operation) THEN
        RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;
    IF allowance.requests_occupied>=allowance.request_limit""",
    )


def joint_body(predecessor: str) -> str:
    return replace_once(
        predecessor,
        _JOINT_UNKNOWN,
        """        IF NOT is_cleanup AND gmi.source_provider_unknown(
            trial.trial_id,provider_name,p_run) THEN
            RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;""",
    )
