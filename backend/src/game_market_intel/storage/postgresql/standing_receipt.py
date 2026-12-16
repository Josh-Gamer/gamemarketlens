"""Narrow, read-only scope receipts. No access to the observation payload."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.search_observation import _SESSION
from game_market_intel.storage.postgresql.standing_draw import CURRENT, SEARCH_END
from game_market_intel.storage.postgresql.standing_observation import SEARCH_SETTLED

STATUS = "provider_interval_receipt(uuid,text,text)"


def receipt() -> str:
    """No result here is authority to reissue a request."""
    return f"""
CREATE FUNCTION gmi.provider_interval_receipt(
    p_request uuid,p_scope text,p_decision text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $receipt$
DECLARE d jsonb;
BEGIN
{OPERATOR_GUARD}
    SELECT jsonb_build_object(
        'cycle',i.cycle,'deadline',s.deadline,'ends',i.ends,
        'withdrawn',EXISTS(SELECT FROM gmi.provider_decision_stops t
                           WHERE t.decision=i.decision),
        'stopped',EXISTS(SELECT FROM gmi.provider_scope_stops t
                         WHERE t.execution_permit=p_scope),
        'history',coalesce((
           SELECT jsonb_agg(jsonb_build_object(
               'cycle',v.cycle,'ordinal',o.ordinal,'observation',o.observation,
               'lane',o.lane,'repair',o.recovery IS NOT NULL,'expires',o.expires,
               'claimed',c.request IS NOT NULL,'registered',r.request IS NOT NULL,
               'http',CASE WHEN c.request IS NULL THEN 0 ELSE o.http END,
               'bytes',CASE WHEN c.request IS NULL THEN 0 ELSE o.bytes_reserved END,
               'closed_stage',EXISTS(SELECT FROM gmi.provider_turn_facts f
                               WHERE f.request=r.request AND f.stage='closed'),
               'igdb_reconciled',EXISTS(
                   SELECT FROM gmi.research_trial_discovery_runs child
                   JOIN gmi.provider_turn_cells cell ON cell.request=child.operation_id
                   WHERE child.operation_id=r.request AND child.owner_user_id=s.owner_id
                     AND child.closed AND NOT child.failed AND cell.envelope IS NULL
                     AND (SELECT count(DISTINCT f.stage) FROM gmi.provider_turn_facts f
                          WHERE f.request=r.request
                            AND f.stage IN (
                                'observed','revoked','destroyed','closed'))=4
                     AND (SELECT count(*) FROM gmi.research_trial_discovery b
                          WHERE b.operation_id=r.request AND b.provider='igdb'
                            AND b.completed AND b.response_observed)=4),
               'search_settled',CASE WHEN c.purpose='name' THEN ({SEARCH_SETTLED}) END,
               'search_failed',CASE WHEN c.purpose='name' THEN (
                    SELECT parent_run.failed
                    FROM gmi.research_trial_discovery_runs parent_run
                    WHERE parent_run.operation_id=c.parent AND parent_run.closed) END,
               'wikidata_permits',CASE WHEN c.purpose='name' THEN (
                    SELECT count(*) FROM gmi.research_trial_discovery b
                    WHERE b.operation_id=c.parent AND b.provider='wikidata') END)
               ORDER BY v.cycle,o.ordinal)
           FROM gmi.provider_intervals v JOIN gmi.provider_observations o
             USING(execution_permit)
           LEFT JOIN gmi.provider_draws c USING(execution_permit,ordinal,observation)
           LEFT JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
           WHERE v.decision=i.decision AND NOT EXISTS(
               SELECT FROM gmi.provider_observations later
               WHERE later.replaces=o.observation)), '[]'::jsonb))
       INTO STRICT d
       FROM gmi.provider_intervals i JOIN gmi.provider_scopes s
            USING(execution_permit)
       JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
       JOIN gmi.evaluation_source_windows w USING(sample)
       WHERE i.execution_permit=p_scope AND s.request=p_request
         AND i.decision=p_decision
         AND i.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex');
    RETURN d;
END
$receipt$;
REVOKE ALL ON FUNCTION gmi.{STATUS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{STATUS} TO gmi_operator_runtime;
"""


def companion() -> str:
    """The search channel holds the SC130 session lock through actual send."""
    return f"""
CREATE FUNCTION gmi.provider_name_current(
    p_owner uuid,p_trial uuid,p_build text,p_fence text,p_scope text,
    p_parent uuid,p_request uuid,p_name text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $companion$
BEGIN
    PERFORM gmi.password_policy_lock();
    RETURN p_owner=nullif(current_setting('app.current_user_id',true),'')::uuid
        AND gmi.password_business_guard(p_owner) IS TRUE
        AND gmi.private_research_member(p_owner,p_trial) IS TRUE
        AND gmi.designated_test_account(p_owner) IS TRUE
        AND EXISTS(
            SELECT FROM gmi.provider_draws c
            JOIN gmi.provider_observations x USING(execution_permit,ordinal,observation)
            JOIN gmi.provider_scopes a USING(execution_permit)
            JOIN gmi.provider_turn_reviews r
              ON r.execution_permit=c.execution_permit AND r.request=c.request
            JOIN gmi.provider_turn_orders o ON o.request=c.request
            JOIN gmi.research_trial_discovery_runs d ON d.operation_id=c.parent
            WHERE c.execution_permit=p_scope AND c.parent=p_parent AND {_SESSION}
              AND clock_timestamp()<{SEARCH_END}
              AND gmi.provider_pair(p_scope,x.witness::jsonb#>
                  '{{evidence,manifest,clearance,joint,discovery}}',p_request)
              AND a.deployment=p_build AND a.owner_id=p_owner AND a.isolation=p_fence
              AND c.request=p_request AND c.purpose='name' AND c.binding=p_name
              AND r.use_case='name' AND o.inserted_xid<>pg_current_xact_id()
              AND x.approved<=clock_timestamp() AND clock_timestamp()<x.expires
              AND NOT EXISTS(SELECT FROM gmi.provider_scope_stops t
                             WHERE t.execution_permit=p_scope)
              AND NOT EXISTS(SELECT FROM gmi.provider_turn_facts f
                  WHERE f.request=c.request AND f.stage IN (
                    'withdrawn','unknown','uncertain','rejected',
                    'cancelled','unavailable'))
              AND NOT EXISTS(SELECT FROM gmi.evaluation_source_results
                             WHERE permit=a.origin)
              AND NOT EXISTS(SELECT FROM gmi.evaluation_source_windows
                             WHERE stopped_at IS NULL)
              AND NOT EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
              AND NOT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
              AND gmi.provider_turn_other_unknown(p_trial,'igdb',p_request) IS FALSE);
END
$companion$;
REVOKE ALL ON FUNCTION gmi.{CURRENT} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CURRENT} TO gmi_authenticated_runtime;
"""
