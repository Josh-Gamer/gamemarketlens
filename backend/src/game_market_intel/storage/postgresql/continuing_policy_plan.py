"""Finite request derivation from an explicitly continuing policy.

The original two-argument function and finite policies keep their semantics.
No wall clock, infinity sentinel or stored policy rewrite participates in the
new immutable overload. Its timestamp is the original request creation time.
"""

# Reviewed successor SQL; installed only by the candidate successor installer.
# ruff: noqa: E501

SIGNATURE = "automatic_strategy_plan(uuid,jsonb,timestamptz)"

PLAN = """
CREATE FUNCTION gmi.automatic_strategy_plan(p_owner uuid,p_policy jsonb,p_created timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $continuing_strategy$
DECLARE budget jsonb; deadline timestamptz; source_end timestamptz;
    grant_row jsonb; grants jsonb:='[]'::jsonb; rendered text; plan_end text;
BEGIN
    IF p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v3' THEN
        RETURN gmi.automatic_strategy_plan(p_owner,p_policy);
    END IF;
    IF p_created IS NULL OR NOT isfinite(p_created)
       OR p_policy->'expires_at' IS DISTINCT FROM 'null'::jsonb
       OR p_policy->>'audience' IS DISTINCT FROM 'all_admitted'
       OR jsonb_typeof(p_policy->'source_grants') IS DISTINCT FROM 'array'
    THEN RAISE EXCEPTION 'Continuing request authority unavailable.'; END IF;
    budget:=jsonb_build_object('version','automatic-product-v1',
        'policy_revision',p_policy->'revision','plan_sha256',repeat('0',64),
        'profiles',CASE WHEN p_policy->'profile_permission'='null'::jsonb THEN 0
            ELSE 1+(p_policy->>'maximum_comparisons')::integer END,
        'histories',CASE WHEN p_policy->'history_permission'='null'::jsonb THEN 0 ELSE 1 END);
    deadline:=p_created+make_interval(secs=>gmi.automatic_product_seconds(budget));
    plan_end:=to_char(deadline AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS')
        || CASE WHEN extract(microseconds FROM deadline)::bigint%1000000=0 THEN ''
            ELSE to_char(deadline AT TIME ZONE 'UTC','.US') END || 'Z';
    FOR grant_row IN SELECT value FROM jsonb_array_elements(p_policy->'source_grants') LOOP
        IF grant_row->>'version' IS DISTINCT FROM 'strategic-source-permission-v2'
           OR COALESCE(jsonb_typeof(grant_row->'expires_at'),'') NOT IN ('null','string')
           OR (grant_row->>'expires_at' IS NOT NULL
                AND NOT isfinite((grant_row->>'expires_at')::timestamptz))
        THEN RAISE EXCEPTION 'Continuing source permission unavailable.'; END IF;
        source_end:=least(deadline,(grant_row->>'expires_at')::timestamptz);
        rendered:=to_char(source_end AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS')
            || CASE WHEN extract(microseconds FROM source_end)::bigint%1000000=0 THEN ''
                ELSE to_char(source_end AT TIME ZONE 'UTC','.US') END || 'Z';
        grants:=grants || jsonb_build_array(grant_row || jsonb_build_object(
            'version','strategic-source-use-v1','expires_at',rendered));
    END LOOP;
    RETURN gmi.automatic_strategy_plan(p_owner,p_policy || jsonb_build_object(
        'expires_at',plan_end,'source_grants',grants));
END;
$continuing_strategy$;
"""


def collection_binding() -> str:
    """Local projection only; persisted policy/plan bytes are never changed."""
    expressions = []
    for key in ("profile_permission", "history_permission"):
        expressions.append(
            f"""'{key}',CASE WHEN policy->'{key}'='null'::jsonb THEN 'null'::jsonb
                ELSE jsonb_set(policy->'{key}','{{expires_at}}',
                    CASE WHEN (policy#>>'{{{key},expires_at}}')::timestamptz
                        <(execution.plan#>>'{{model_plan,expires_at}}')::timestamptz
                    THEN policy#>'{{{key},expires_at}}'
                    ELSE execution.plan#>'{{model_plan,expires_at}}' END) END"""
        )
    return (
        "\n    IF policy->>'version'='uniform-research-policy-v3' THEN\n"
        "        policy:=policy || jsonb_build_object("
        + ",\n".join(expressions)
        + ");\n    END IF;\n"
    )
