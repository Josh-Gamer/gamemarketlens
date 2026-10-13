"""Candidate binding of B source publication to the existing model ledger.

The successor keeps A's fee, daily-product, session and recovery mutations. Only
a collected V2 source run may publish a V2 artifact, with its exact saved bundle.
This module is not installed by current migrations or production admission.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

GUARD_SIGNATURE = "competition_model_guard(uuid,text,uuid,text,text,jsonb,jsonb,bytea)"
COMMAND_SIGNATURE = (
    "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)"
)

# Internal-only helper. The caller already owns the daily/execution/model locks.
# Settlement/failure never needs a new source permission and does not call it.
GUARD = """
CREATE FUNCTION gmi.competition_model_guard(
    p_owner uuid,p_report text,p_run uuid,p_action text,p_binding text,
    p_plan jsonb,p_inputs jsonb,p_payload bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_model$
DECLARE item gmi.competition_collection_runs%ROWTYPE;
    parent gmi.daily_product_attempts%ROWTYPE;
    saved bytea; expected jsonb; actual jsonb; document jsonb; stamp timestamptz;
BEGIN
    SELECT * INTO item FROM gmi.competition_collection_runs WHERE run_id=p_run;
    IF item.run_id IS NULL THEN RETURN false; END IF;
    IF p_action NOT IN ('reserve','dispatch','complete') OR p_action IS NULL
       OR item.owner_user_id IS DISTINCT FROM p_owner
       OR item.report_id IS DISTINCT FROM p_report
       OR item.binding_sha256 IS DISTINCT FROM p_binding
       OR item.plan->'model_plan' IS DISTINCT FROM p_plan
       OR item.state IS DISTINCT FROM 'collected'
    THEN RAISE EXCEPTION 'Competitive model binding unavailable.'; END IF;
    PERFORM gmi.competition_collection_command(
        p_owner,p_report,p_run,'inspect',NULL,p_binding,item.plan,NULL);
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Competitive model authorization unavailable.'; END IF;
    SELECT * INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=item.product_attempt_id;
    IF parent.state->>'closed_at' IS NOT NULL
       OR parent.state->>'request_sha256' IS DISTINCT FROM item.product_request_sha256
       OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
           WHERE owner_user_id=p_owner AND enabled AND plan=item.plan)
    THEN RAISE EXCEPTION 'Competitive model parent unavailable.'; END IF;
    saved:=gmi.read_competition_collection(p_owner,p_report,p_run);
    IF saved IS NULL OR encode(sha256(saved),'hex') IS DISTINCT FROM item.bundle_sha256
    THEN RAISE EXCEPTION 'Competitive model evidence unavailable.'; END IF;
    SELECT jsonb_agg(jsonb_build_object('report_id',report_id,
        'original_sha256',original_sha256) ORDER BY report_id) INTO expected
        FROM gmi.competition_collection_inputs WHERE owner_user_id=p_owner AND run_id=p_run;
    SELECT jsonb_agg(value ORDER BY value->>'report_id') INTO actual
        FROM jsonb_array_elements(p_inputs);
    IF expected IS NULL OR actual IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Competitive model originals differ.'; END IF;
    IF p_action='complete' THEN
        IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
        THEN RAISE EXCEPTION 'Competitive publication bytes unavailable.'; END IF;
        document:=convert_from(p_payload,'UTF8')::jsonb;
        IF document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v2'
           OR document#>'{artifact,bundle}' IS DISTINCT FROM convert_from(saved,'UTF8')::jsonb
        THEN RAISE EXCEPTION 'Competitive publication evidence differs.'; END IF;
    END IF;
    -- Source collection is already closed. Its deadline is not the model
    -- deadline: the frozen total envelope includes queue, two roles and close.
    -- Recheck time after original-row waits and parsing, using the original
    -- collection start, without extending any session or model-role lease.
    stamp:=clock_timestamp();
    IF stamp>=item.created_at+make_interval(secs=>(item.plan->>'deadline_seconds')::integer)
       OR (p_plan->>'expires_at')::timestamptz<=stamp
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'source_grants')
           WHERE (value->>'expires_at')::timestamptz<=stamp)
       OR EXISTS(SELECT 1 FROM (
           SELECT value FROM jsonb_array_elements(item.plan->'profiles')
           UNION ALL SELECT value->'use' FROM jsonb_array_elements(item.plan->'histories')
       ) AS grants WHERE (value->>'expires_at')::timestamptz<=stamp
           OR (value->>'retention_until')::timestamptz<=stamp)
    THEN RAISE EXCEPTION 'Competitive model authority expired.'; END IF;
    RETURN true;
END;
$competition_model$;
"""  # noqa: E501


def command_body(predecessor: str) -> str:
    """Extend the exact current command; fail closed on a different predecessor."""
    body = replace_once(
        predecessor,
        "    document jsonb;\n",
        "    document jsonb;\n"
        "    publication_bundle jsonb;\n"
        "    competition boolean:=false;\n",
    )
    body = replace_once(
        body,
        "    stamp:=clock_timestamp();\n    IF p_action='reserve' THEN",
        """    IF p_action IN ('reserve','dispatch','complete') THEN
        competition:=gmi.competition_model_guard(
            p_owner,p_report,p_run,p_action,p_binding,p_plan,p_inputs,p_payload);
    END IF;
    stamp:=clock_timestamp();
    IF p_action='reserve' THEN""",
    )
    body = replace_once(
        body,
        "document->>'schema_version' IS DISTINCT FROM 'saved_strategic_research_v1'",
        "document->>'schema_version' IS DISTINCT FROM (CASE WHEN competition\n"
        "                THEN 'saved_strategic_research_v2'\n"
        "                ELSE 'saved_strategic_research_v1' END)",
    )
    body = replace_once(
        body,
        """            IF jsonb_typeof(document#>'{artifact,bundle,scope,subjects}')""",
        """            publication_bundle:=CASE WHEN competition
                THEN document#>'{artifact,bundle,base}'
                ELSE document#>'{artifact,bundle}' END;
            IF jsonb_typeof(publication_bundle#>'{scope,subjects}')""",
    )
    for old, new in (
        (
            "document#>>'{artifact,bundle,scope,subjects,0,original_report_id}'",
            "publication_bundle#>>'{scope,subjects,0,original_report_id}'",
        ),
        (
            "document#>'{artifact,bundle,synthetic}'",
            "publication_bundle->'synthetic'",
        ),
        (
            "document#>'{artifact,bundle,scope,subjects}') AS s)",
            "publication_bundle#>'{scope,subjects}') AS s)",
        ),
    ):
        body = replace_once(body, old, new)

    return body
