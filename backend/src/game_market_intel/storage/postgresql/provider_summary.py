"""SC129. Account A can inspect aggregate evidence, never application secrets."""

from game_market_intel.storage.postgresql.evaluation_schedule import groups

READ = "read_administration_provider_health(uuid)"


def health() -> str:
    # Journal dispatch facts are already linked to discovery permits. Count
    # permits once, and cleanup confirmations only from the custody register.
    return f"""
CREATE FUNCTION gmi.read_administration_provider_health(p_actor uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $health$
DECLARE summary jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    WITH facts AS (
      SELECT request,stage,recorded FROM gmi.lookup_facts
      UNION ALL
      SELECT request,stage,recorded FROM gmi.provider_turn_facts
    ), reviewed AS (
      SELECT request FROM gmi.lookup_orders
      UNION ALL SELECT request FROM gmi.provider_turn_orders
    ), operations AS (
      SELECT o.request, max(recorded) AS last_at,
        bool_or(stage='revoked') AS revoked,
        bool_or(stage='destroyed') AS destroyed,
        bool_or(stage='issuing') AS issuing,
        bool_or(stage IN ('unknown','uncertain')) AS uncertain,
        bool_or(stage='withdrawn') AS withdrawn,
        bool_or(stage='closed') AS closed
      FROM reviewed o LEFT JOIN facts f USING(request) GROUP BY o.request
    ), permits AS (
      SELECT dispatched_at AS issued,request_key AS stage,
             NOT completed OR NOT response_observed AS missing
      FROM gmi.research_trial_discovery WHERE provider='igdb'
    ), historical AS (
      SELECT x.issued,y.permit IS NULL OR NOT y.complete
        OR (x.slot=g.last_pos AND y.status<>200) AS unresolved
      FROM gmi.evaluation_source_calls x
      JOIN (VALUES
{groups()}
      ) g(first_pos,last_pos,supplier,seconds)
        ON x.slot BETWEEN g.first_pos AND g.last_pos AND g.supplier='igdb'
      LEFT JOIN gmi.evaluation_source_results y USING(permit)
    )
    SELECT jsonb_build_object(
      'provider','igdb','observed_at',statement_timestamp(),
      'capacity_available',NULL,'complete_inventory',false,
      'study',(SELECT jsonb_build_object(
        'permits',count(*),'missing_or_failed_cleanup',
        count(*) FILTER (WHERE unresolved),'last_permit',max(issued))
        FROM historical),
      'discovery',(SELECT jsonb_build_object(
        'permits',count(*),'issue',count(*) FILTER (WHERE stage='token'),
        'validate',count(*) FILTER (WHERE stage='validate'),
        'business',count(*) FILTER (WHERE stage='games'),
        'cleanup',count(*) FILTER (WHERE stage='revoke'),
        'unobserved',count(*) FILTER (WHERE missing),'last_permit',max(issued))
        FROM permits),
      'reviewed',(SELECT jsonb_build_object(
        'orders',count(*),'withdrawn',count(*) FILTER (WHERE withdrawn),
        'open',count(*) FILTER (WHERE closed IS NOT TRUE
           AND (withdrawn IS NOT TRUE OR issuing)),
        'cleanup_confirmed',count(*) FILTER (WHERE revoked),
        'destroyed',count(*) FILTER (WHERE destroyed),
        'unreconciled',count(*) FILTER (WHERE issuing AND revoked IS NOT TRUE),
        'unknown',count(*) FILTER (WHERE uncertain),'latest',max(last_at))
        FROM operations),
      'scheduled',(SELECT count(*) FROM gmi.source_turns
        WHERE provider='igdb' AND state IN ('running','waiting'))
    ) INTO summary;
    RETURN summary;
END
$health$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_administration_runtime;
"""
