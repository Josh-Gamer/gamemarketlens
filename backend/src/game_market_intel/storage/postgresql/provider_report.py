"""Bind a standing IGDB draw to the report scheduler and original source grant.

All helpers run inside the existing SC129 private routines. No additional
runtime role receives direct access to a job, provider ledger or grant.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

REVIEW_COLUMNS = """
    queue_id uuid NOT NULL UNIQUE,
    operation_id uuid NOT NULL,
    source_step text NOT NULL,
    joint_grant uuid REFERENCES gmi.joint_source_grants(grant_id),
    CHECK ((use_case='ordinary')=(joint_grant IS NOT NULL)),
    UNIQUE(operation_id,source_step),
"""

DECLARE = """
    queue_id uuid:=nullif(current_setting('app.source_turn_id',true),'')::uuid;
    owner_use text:=current_setting('app.provider_use',true);
    parent_request uuid:=nullif(current_setting('app.provider_parent',true),'')::uuid;
    grant_ref uuid:=nullif(current_setting('app.provider_grant',true),'')::uuid;
    original_step text:='primary';
    original_run gmi.joint_runs%ROWTYPE;
    access_row gmi.joint_source_grants%ROWTYPE;
    collection gmi.competition_collection_runs%ROWTYPE;
    view_result jsonb;
"""

# Registration accepts exactly one preexisting IGDB slot for reports. All
# other uses still require a quiet scheduler and enter after registration.
ADMIT = """
    IF owner_use IN ('ordinary','discovery','reference') THEN
        original_step:=CASE WHEN owner_use='ordinary' THEN 'igdb'
                            ELSE 'competition-igdb-'||p_subject::text END;
        IF parent_request IS NULL OR parent_request=p_request OR NOT EXISTS(
           SELECT FROM gmi.source_turns t WHERE t.request_id=queue_id
             AND t.operation_id=parent_request AND t.purpose='report'
             AND t.provider='igdb' AND t.state='running'
             AND t.step=original_step AND t.owner_user_id=p_owner
             AND least(t.lease_until,t.parent_deadline)>
                 clock_timestamp()+make_interval(secs=>p_cleanup))
        THEN RAISE EXCEPTION 'Missing report turn'; END IF;
        PERFORM gmi.source_dispatch_guard(p_owner,parent_request,'igdb',
                                          'report',original_step,false);
        IF owner_use='ordinary' THEN
            SELECT j.* INTO STRICT original_run FROM gmi.joint_runs j
              JOIN gmi.joint_identity_manifests m USING(manifest_id)
              JOIN gmi.research_trial_manifests tm USING(manifest_id)
              WHERE j.owner_user_id=p_owner AND j.run_id=parent_request
                AND j.scope_sha256=current_setting('app.provider_binding',true)
                AND j.scope_sha256=m.scope_sha256 AND tm.trial_id=trial
                AND m.owner_user_id=p_owner AND NOT j.closed AND NOT m.revoked
                AND EXISTS(SELECT FROM jsonb_array_elements(m.scope->'bindings') b
                   WHERE b->>'stream'='igdb' AND b->>'provider_id'=p_subject::text)
              FOR UPDATE OF j;
            SELECT * INTO STRICT access_row FROM gmi.joint_source_grants
              WHERE grant_id=grant_ref AND window_reference=original_run.manifest_id
                AND owner_user_id=p_owner AND provider='igdb'
                AND request_limit-requests_occupied>=4
                AND byte_limit-bytes_occupied>=279552 FOR UPDATE;
            view_result:=gmi.joint_source_command_before_trial(
                p_owner,parent_request,'source',original_run.manifest_id,
                original_run.scope_sha256,grant_ref,NULL,'igdb',NULL,NULL);
            IF view_result->>'outcome' IS DISTINCT FROM 'source_ready'
               OR coalesce(view_result->>'official_site_metadata','false')
                  IS DISTINCT FROM current_setting('app.provider_sites',true)
               OR coalesce(view_result->>'official_site_http_candidates','false')
                  IS DISTINCT FROM current_setting('app.provider_http_sites',true)
               OR EXISTS(SELECT FROM gmi.joint_source_permits
                         WHERE run_id=parent_request AND stream='igdb')
            THEN RAISE EXCEPTION 'Original joint grant unavailable'; END IF;
        ELSE
            SELECT * INTO STRICT collection FROM gmi.competition_collection_runs
              WHERE run_id=parent_request AND owner_user_id=p_owner
                AND state='collecting'
                AND binding_sha256=current_setting('app.provider_binding',true)
                AND source_deadline_at>clock_timestamp()+make_interval(secs=>p_cleanup)
              FOR UPDATE;
            IF grant_ref IS NOT NULL
               OR NOT EXISTS(SELECT FROM jsonb_array_elements(
                    collection.plan->'profiles') u WHERE u->>'igdb_id'
                     =current_setting('app.provider_target',true))
               OR (current_setting('app.provider_target',true)=p_subject::text)
                    IS DISTINCT FROM (owner_use='discovery')
               OR (owner_use='discovery' AND EXISTS(
                    SELECT FROM gmi.provider_turn_reviews r
                    WHERE r.operation_id=parent_request))
               OR (owner_use='reference' AND NOT EXISTS(
                    SELECT FROM gmi.provider_turn_reviews r
                    JOIN gmi.provider_turn_facts f USING(request)
                    WHERE r.operation_id=parent_request AND r.use_case='discovery'
                      AND r.source_step='competition-igdb-'||
                          current_setting('app.provider_target',true)
                      AND f.stage='closed'))
               OR (SELECT count(*) FROM jsonb_array_elements(
                   collection.collection_receipts) e
                   WHERE e#>>'{call,call_id}' IN (
                     'igdb-'||p_subject||'-token','igdb-'||p_subject||'-validate',
                     'igdb-'||p_subject||'-games','igdb-'||p_subject||'-revoke')
                   AND e->>'state'='reserved')<>4
            THEN RAISE EXCEPTION 'Original competition plan unavailable'; END IF;
        END IF;
    ELSIF parent_request IS NOT NULL OR grant_ref IS NOT NULL OR EXISTS(
          SELECT FROM gmi.source_turns WHERE request_id=queue_id)
    THEN RAISE EXCEPTION 'Unexpected report binding'; END IF;
"""


def register(sql: str) -> str:
    sql = replace_once(sql, "p_previous uuid;", "p_previous uuid;" + DECLARE)
    sql = replace_once(
        sql,
        "OR EXISTS(SELECT FROM gmi.source_turns WHERE provider='igdb'",
        """OR EXISTS(SELECT FROM gmi.source_turns WHERE provider='igdb'
                    AND (parent_request IS NULL OR request_id<>queue_id)""",
    )
    sql = replace_once(
        sql,
        "    INSERT INTO gmi.provider_turn_orders",
        ADMIT + "    INSERT INTO gmi.provider_turn_orders",
    )
    return replace_once(
        sql,
        "p_approved,a.starts)\n        FROM gmi.provider_scopes",
        """p_approved,a.starts),
            queue_id,coalesce(parent_request,p_request),original_step,grant_ref
        FROM gmi.provider_scopes""",
    )


def binding(sql: str) -> str:
    anchor = "JOIN gmi.source_turns t ON t.operation_id=o.request"
    if sql.count(anchor) != 2:
        raise ValueError("Unexpected scheduler joins.")
    sql = sql.replace(
        anchor,
        """JOIN gmi.provider_turn_reviews link ON link.request=o.request
      JOIN gmi.source_turns t ON t.request_id=link.queue_id
        AND t.operation_id=link.operation_id AND t.step=link.source_step""",
    )
    return replace_once(
        sql,
        "t.purpose='search' AND t.step='primary'",
        """t.purpose=CASE WHEN link.source_step<>'primary' THEN 'report'
            WHEN link.use_case IN ('name','exact') THEN 'search' ELSE 'prepare' END""",
    )


def inspection(sql: str) -> str:
    sql = replace_once(
        sql,
        "parent_end:=gmi.source_parent_deadline(a.owner_id,p_request,'search');",
        """SELECT gmi.source_parent_deadline(a.owner_id,t.operation_id,t.purpose)
      INTO parent_end FROM gmi.source_turns t
      JOIN gmi.provider_turn_reviews r ON r.queue_id=t.request_id
      JOIN gmi.research_trial_discovery_runs d ON d.operation_id=r.request
      WHERE r.request=p_request AND NOT d.closed;""",
    )
    sql = replace_once(
        sql,
        """WHERE t.operation_id=p_request AND t.state='running'
            AND t.provider='igdb' AND t.step='primary' AND t.purpose='search'""",
        """JOIN gmi.provider_turn_reviews link ON link.queue_id=t.request_id
        WHERE link.request=p_request AND t.state='running' AND t.provider='igdb'""",
    )
    return replace_once(
        sql,
        """d JOIN gmi.source_turns t
              USING(operation_id)
            WHERE d.operation_id=p_request AND t.provider='igdb' """
        "AND t.step='primary'",
        """d JOIN gmi.provider_turn_reviews r ON r.request=d.operation_id
            JOIN gmi.source_turns t ON t.request_id=r.queue_id
            WHERE d.operation_id=p_request AND t.provider='igdb'""",
    )


def custody(sql: str) -> str:
    sql = replace_once(
        sql,
        "WHERE t.operation_id=p_request AND t.provider='igdb'",
        """JOIN gmi.provider_turn_reviews r ON r.queue_id=t.request_id
                WHERE r.request=p_request AND t.provider='igdb'""",
    )
    return replace_once(
        sql,
        "gmi.source_parent_deadline(a.owner_id,p_request,'search')",
        "gmi.source_parent_deadline(a.owner_id,t.operation_id,t.purpose)",
    )
