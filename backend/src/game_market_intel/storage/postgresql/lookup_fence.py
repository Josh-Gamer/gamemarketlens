"""SC128 shared checks for the single reviewed discovery operation."""

SCOPE = "lookup_bound(uuid,text,text)"
LIVE = "lookup_enabled(uuid)"
READ = "lookup_read(uuid,text,text)"

BINDING = """
CREATE FUNCTION gmi.lookup_bound(p_request uuid,p_assignment text,p_clearance text)
RETURNS gmi.lookup_orders LANGUAGE plpgsql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $scope$
DECLARE a gmi.lookup_orders%ROWTYPE;
BEGIN
    SELECT o.* INTO STRICT a FROM gmi.lookup_orders o
      JOIN gmi.research_trial_discovery_runs d ON d.operation_id=o.request
      JOIN gmi.evaluation_source_calls c ON o.origin=c.permit
      JOIN gmi.evaluation_source_windows w ON c.sample=w.sample
      JOIN gmi.source_turns t ON t.operation_id=o.request
      WHERE o.request=p_request AND o.assignment=p_assignment
            AND o.clearance=p_clearance
        AND o.owner_id=nullif(current_setting('app.current_user_id',true),'')::uuid
        AND d.owner_user_id=o.owner_id AND w.trial_id=d.trial_id
        AND t.request_id=nullif(current_setting('app.source_turn_id',true),'')::uuid
        AND t.purpose='search' AND t.step='primary' AND t.provider='igdb'
        AND t.owner_user_id=o.owner_id AND t.session_id=d.session_id
        AND t.credential_digest=d.credential_digest
        AND t.session_id=
            nullif(current_setting('app.password_session_id',true),'')::uuid
        AND t.session_policy=
            nullif(current_setting('app.password_policy_version',true),'')
        AND t.credential_digest=decode(nullif(
            current_setting('app.password_credential_digest',true),''),'hex')
        AND d.admitted_at>=o.authorized
        AND o.inserted_xid IS DISTINCT FROM pg_current_xact_id_if_assigned();
    RETURN a;
END
$scope$;
REVOKE ALL ON FUNCTION gmi.lookup_bound(uuid,text,text) FROM PUBLIC;

CREATE FUNCTION gmi.lookup_enabled(p_request uuid)
RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $enabled$
    SELECT EXISTS (
        SELECT FROM gmi.lookup_orders o
        JOIN gmi.research_trial_discovery_runs d ON d.operation_id=o.request
        JOIN gmi.source_turns t ON t.operation_id=o.request
        JOIN gmi.evaluation_source_calls c ON c.permit=o.origin
        JOIN gmi.evaluation_source_windows w USING(sample)
        WHERE o.request=p_request AND NOT d.closed AND t.state='running'
          AND t.provider='igdb' AND w.stopped_at IS NOT NULL
          AND w.owner_id=o.owner_id AND w.trial_id=d.trial_id
          AND NOT EXISTS(SELECT FROM gmi.evaluation_source_results
            WHERE permit=o.origin)
          AND NOT EXISTS(SELECT FROM gmi.lookup_facts f
                         WHERE f.request=o.request AND f.stage='withdrawn')
          AND NOT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
          AND NOT EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
          AND NOT EXISTS(SELECT FROM gmi.evaluation_source_windows
            WHERE stopped_at IS NULL)
          AND NOT EXISTS(SELECT FROM gmi.source_turns s WHERE s.provider='igdb'
                         AND s.request_id<>t.request_id
            AND s.state IN ('waiting','running'))
          AND gmi.designated_test_account(o.owner_id) IS TRUE
          AND gmi.lookup_other_unknown(d.trial_id,'igdb',p_request) IS FALSE
          AND gmi.private_research_member(o.owner_id,d.trial_id) IS TRUE
          AND gmi.password_business_guard(o.owner_id) IS TRUE
          AND clock_timestamp()+make_interval(secs=>o.cleanup_seconds)
              <least(o.deadline,t.lease_until,t.parent_deadline,
                  (SELECT min(f.expires) FROM gmi.lookup_facts f
            WHERE f.request=p_request))
    )
$enabled$;
REVOKE ALL ON FUNCTION gmi.lookup_enabled(uuid) FROM PUBLIC;
"""


def inspection() -> str:
    """Owner- and session-bound metadata without the encrypted cell."""
    return f"""
CREATE FUNCTION gmi.lookup_read(p_request uuid,p_assignment text,p_clearance text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $inspect$
DECLARE a gmi.lookup_orders%ROWTYPE; items jsonb; enabled boolean;
            source_end timestamptz;
    parent_end timestamptz; moment timestamptz;
BEGIN
    a:=gmi.lookup_bound(p_request,p_assignment,p_clearance);
    parent_end:=gmi.source_parent_deadline(a.owner_id,p_request,'search');
    SELECT least(a.deadline,parent_end,t.lease_until,t.parent_deadline,
                  (SELECT min(expires) FROM gmi.lookup_facts WHERE request=p_request))
        INTO source_end FROM gmi.source_turns t
        WHERE t.operation_id=p_request AND t.state='running'
            AND t.provider='igdb' AND t.step='primary' AND t.purpose='search'
            AND parent_end IS NOT NULL;
    enabled:=source_end IS NOT NULL AND gmi.lookup_enabled(p_request);
    SELECT coalesce(jsonb_agg(to_jsonb(f)-'recorded_xid'
            ORDER BY f.ordinal),'[]'::jsonb)
        INTO items FROM gmi.lookup_facts f WHERE f.request=p_request;
    moment:=clock_timestamp();
    RETURN jsonb_build_object('order',to_jsonb(a)-'actor'-'inserted_xid',
        'enabled',enabled AND moment+make_interval(secs=>a.cleanup_seconds)<source_end,
        'cleanup',source_end IS NOT NULL AND moment<source_end,
        'cell_digest',(SELECT encode(sha256(envelope),'hex')
                       FROM gmi.lookup_cells WHERE request=p_request),
        'parent',(SELECT jsonb_build_object('closed',d.closed,
                  'failed',d.failed,'turn',t.state)
            FROM gmi.research_trial_discovery_runs d JOIN gmi.source_turns t
              USING(operation_id)
            WHERE d.operation_id=p_request AND t.provider='igdb' AND t.step='primary'),
        'source_end',source_end,'facts',items,'at',moment);
END
$inspect$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""
