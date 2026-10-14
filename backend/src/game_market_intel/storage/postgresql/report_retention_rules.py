"""Explicit report-bound custody; finite predecessor grants are never renewed.

These transformations are successor components, not runtime installers. Their
caller must admit the exact predecessor and own an isolated/approved transaction.
Execution expiry, owner/session checks and source/model budgets remain intact.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed, count-checked PostgreSQL fragments.
# ruff: noqa: E501


def plan_version(previous: str, expression: str) -> str:
    return replace_once(
        previous,
        expression + " IS DISTINCT FROM 'strategic-competition-plan-v2'",
        "COALESCE(" + expression + ",'') NOT IN "
        "('strategic-competition-plan-v2','strategic-competition-plan-v3')",
    )


def collection_validator(previous: str) -> str:
    value = plan_version(previous, "p_plan->>'version'")
    value = replace_once(
        value,
        "    FOR source_use IN\n",
        """    IF (p_plan->>'version'='strategic-competition-plan-v3') IS DISTINCT FROM
        EXISTS(SELECT 1 FROM (
            SELECT value FROM jsonb_array_elements(p_plan->'profiles')
            UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
        ) uses WHERE value->'retention_until'='null'::jsonb)
    THEN RAISE EXCEPTION 'Competitive retention version differs.'; END IF;
    FOR source_use IN
""",
    )
    value = replace_once(
        value,
        "source_use->>'expires_at' IS NULL OR source_use->>'retention_until' IS NULL",
        """source_use->>'expires_at' IS NULL
           OR COALESCE(jsonb_typeof(source_use->'retention_until'),'') NOT IN ('string','null')""",
    )
    for family in ("igdb-profile", "itad-history"):
        value = replace_once(
            value,
            f"source_use->>'version' IS DISTINCT FROM 'strategic-{family}-use-v1'",
            f"""source_use->>'version' IS DISTINCT FROM (CASE
                WHEN source_use->'retention_until'='null'::jsonb
                THEN 'strategic-{family}-use-v2' ELSE 'strategic-{family}-use-v1' END)""",
        )
    # Existing finite/isfinite and later-than-expiry predicates still apply to
    # every string timestamp. Explicit JSON null is admitted only by v2 use/v3 plan.
    return value


def uniform_validator(previous: str) -> str:
    value = replace_once(
        previous,
        "p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v1'",
        """COALESCE(p_policy->>'version','') NOT IN
            ('uniform-research-policy-v1','uniform-research-policy-v2')""",
    )
    value = replace_once(
        value,
        "    FOREACH field IN ARRAY ARRAY['profile_permission','history_permission'] LOOP",
        """    IF (p_policy->>'version'='uniform-research-policy-v2') IS DISTINCT FROM
        EXISTS(SELECT 1 FROM unnest(ARRAY['profile_permission','history_permission']) AS key
            WHERE p_policy#>ARRAY[key,'retention_until']='null'::jsonb)
    THEN RAISE EXCEPTION 'Uniform retention version differs.'; END IF;
    FOREACH field IN ARRAY ARRAY['profile_permission','history_permission'] LOOP""",
    )
    return replace_once(
        value,
        "source_use->>'expires_at' IS NULL OR source_use->>'retention_until' IS NULL",
        """source_use->>'expires_at' IS NULL
           OR COALESCE(jsonb_typeof(source_use->'retention_until'),'') NOT IN ('string','null')""",
    )


def source_command(previous: str) -> str:
    return replace_once(
        previous,
        "OR NULLIF(source_use->>'retention_until','') IS NULL",
        """OR (source_use->'retention_until'='null'::jsonb
                        AND (p_plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v3'
                            OR COALESCE(source_use->>'version','') NOT IN
                                ('strategic-igdb-profile-use-v2','strategic-itad-history-use-v2')))
                   OR COALESCE(jsonb_typeof(source_use->'retention_until'),'') NOT IN ('string','null')""",
    )


def automatic_registration(previous: str) -> str:
    value = plan_version(previous, "plan->>'version'")
    for permission, family in (
        ("profile_permission", "igdb-profile"),
        ("history_permission", "itad-history"),
    ):
        value = replace_once(
            value,
            f"'version','strategic-{family}-use-v1'",
            f"""'version',CASE WHEN policy#>'{{{permission},retention_until}}'='null'::jsonb
                THEN 'strategic-{family}-use-v2' ELSE 'strategic-{family}-use-v1' END""",
        )
    return value


def candidate_append(previous: str) -> str:
    return replace_once(
        previous,
        "'version','strategic-igdb-profile-use-v1'",
        """'version',CASE WHEN policy#>'{profile_permission,retention_until}'='null'::jsonb
                    THEN 'strategic-igdb-profile-use-v2' ELSE 'strategic-igdb-profile-use-v1' END""",
    )


def publication(previous: str) -> str:
    value = replace_once(
        previous,
        """    SELECT min((value->>'retention_until')::timestamptz) INTO retained_until FROM (
        SELECT value FROM jsonb_array_elements(p_plan->'profiles')
        UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
    ) AS uses;""",
        """    IF p_plan->>'version'='strategic-competition-plan-v3' THEN
        SELECT min((value->>'retention_until')::timestamptz) INTO retained_until FROM (
            SELECT value->'use' AS value FROM jsonb_array_elements(document->'profiles')
            UNION ALL SELECT value#>'{snapshot,use}' FROM jsonb_array_elements(document->'histories')
            UNION ALL SELECT document#>'{discovery,use}' WHERE document->>'discovery' IS NOT NULL
        ) AS uses;
    ELSE
        SELECT min((value->>'retention_until')::timestamptz) INTO retained_until FROM (
            SELECT value FROM jsonb_array_elements(p_plan->'profiles')
            UNION ALL SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
        ) AS uses;
    END IF;""",
    )
    value = replace_once(
        value,
        "AND sha256=payload_hash AND retention_until>stamp)",
        """AND sha256=payload_hash AND (retention_until>stamp
                       OR (retention_until IS NULL AND p_plan->>'version'='strategic-competition-plan-v3')))""",
    )
    value = replace_once(
        value,
        "AND d.retention_until>stamp",
        """AND (d.retention_until>stamp OR (d.retention_until IS NULL
                                AND p_plan->>'version'='strategic-competition-plan-v3'))""",
    )
    return replace_once(
        value,
        "IF retained_until IS NULL OR retained_until<=stamp",
        """IF (retained_until IS NULL
        AND p_plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v3')
       OR retained_until<=stamp""",
    )


def saved_read(previous: str) -> str:
    return replace_once(
        previous,
        "AND a.retention_until>clock_timestamp()",
        """AND (a.retention_until>clock_timestamp() OR (a.retention_until IS NULL
                AND t.plan->>'version'='strategic-competition-plan-v3'))""",
    )


def automatic_authority(previous: str) -> str:
    return replace_once(
        previous,
        "AND d.retention_until>statement_timestamp()",
        """AND (d.retention_until>statement_timestamp() OR (d.retention_until IS NULL
                                AND p_plan->>'version'='strategic-competition-plan-v3'))""",
    )
