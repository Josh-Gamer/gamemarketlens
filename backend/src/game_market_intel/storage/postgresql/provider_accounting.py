"""SC129. One supplier permit with the original report's accounting attached.

The discovery journal owns the shared trial counter. Joint grants and
competitive collection receipts keep their original independent limits.
A failure of either leg aborts both in the same transaction.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def preview(sql: str) -> str:
    """Only return original projection flags. Never change dispatch authority."""
    return replace_once(
        sql,
        "IF NOT is_cleanup AND gmi.source_provider_unknown(",
        """IF NOT is_cleanup AND NOT coalesce(
            p_action='source' AND p_stream='igdb' AND p_key='standing-metadata'
            AND p_permit IS NULL AND p_bytes IS NULL AND trial.private_enabled
            AND EXISTS(SELECT FROM gmi.provider_scopes a
                JOIN gmi.evaluation_source_calls x ON x.permit=a.origin
                JOIN gmi.evaluation_source_windows w USING(sample)
                LEFT JOIN gmi.provider_scope_stops z USING(execution_permit)
                WHERE a.owner_id=p_owner AND w.trial_id=trial.trial_id
                  AND a.purpose LIKE 'product:%'
                  AND 'ordinary'=ANY(string_to_array(substr(a.purpose,9),','))
                  AND clock_timestamp()>=a.starts AND clock_timestamp()<a.deadline
                  AND z.recorded IS NULL),false)
           AND gmi.source_provider_unknown(""",
    )


def unknown(sql: str) -> str:
    # A paired permit is this operation's outstanding send only until the
    # same dispatch fact ceases to be the journal head. No other exemption.
    return replace_once(
        sql,
        "AND g.provider=p_provider AND NOT p.completed",
        """AND g.provider=p_provider AND NOT p.completed
          AND NOT EXISTS(
            SELECT FROM gmi.provider_turn_reviews link
            JOIN gmi.provider_turn_facts f USING(request)
            JOIN gmi.research_trial_discovery d ON d.permit_id=f.permit
            WHERE link.request=p_operation AND link.operation_id=p.run_id
              AND link.joint_grant=p.grant_id AND f.permit=p.permit_id
              AND d.operation_id=link.request AND NOT d.completed
              AND f.stage IN ('issuing','validating','querying','revoking')
              AND NOT EXISTS(SELECT FROM gmi.provider_turn_facts n
                WHERE n.request=f.request AND n.ordinal>f.ordinal))""",
    )


def dispatch(sql: str) -> str:
    sql = replace_once(
        sql,
        "left_bytes<541696",
        """left_bytes<(CASE WHEN current_setting('app.provider_use',true)='ordinary'
                              THEN 279552 ELSE 541696 END)""",
    )
    return replace_once(
        sql,
        "('querying','games',524288)",
        """('querying','games',CASE WHEN current_setting('app.provider_use',true)
            ='ordinary' THEN 262144 ELSE 524288 END)""",
    )


_LOCAL = """
    link gmi.provider_turn_reviews%ROWTYPE;
    original_run gmi.joint_runs%ROWTYPE;
    collection gmi.competition_collection_runs%ROWTYPE;
    result jsonb;
    call_key text;
    measurement jsonb;
"""

# Each successful return uses observed response metadata only. An absent
# response leaves a competition dispatch unresolved, never returned/settled.
_MIRROR = """
    IF link.use_case='ordinary' THEN
        SELECT * INTO STRICT original_run FROM gmi.joint_runs
          WHERE run_id=link.operation_id AND owner_user_id=p_owner;
        IF p_action='permit' AND NOT cleanup THEN
            PERFORM gmi.require_product_job_source(p_owner,link.operation_id,'joint');
        END IF;
        result:=gmi.joint_source_command_before_trial(
            p_owner,link.operation_id,p_action,original_run.manifest_id,
            original_run.scope_sha256,link.joint_grant,p_permit,'igdb',p_key,p_bytes);
        IF result->>'outcome' IS DISTINCT FROM
            (CASE WHEN p_action='permit' THEN 'permitted' ELSE 'observed' END)
           OR (p_action='permit' AND p_key='token' AND
               (result->>'remaining_requests')::int<3)
        THEN RAISE EXCEPTION 'No original report permit'; END IF;
    ELSIF link.use_case IN ('discovery','reference') AND p_action<>'finish' THEN
        SELECT * INTO STRICT collection FROM gmi.competition_collection_runs
          WHERE run_id=link.operation_id AND owner_user_id=p_owner;
        call_key:=substr(link.source_step,13)||'-'||coalesce(p_key,
          (SELECT request_key FROM gmi.research_trial_discovery
           WHERE permit_id=p_permit AND operation_id=p_operation));
        IF p_action='permit' THEN
            IF NOT EXISTS(SELECT FROM jsonb_array_elements(
                collection.collection_receipts) e
                WHERE e#>>'{call,call_id}'=call_key AND e->>'state'='reserved'
                  AND (e#>>'{call,response_bytes}')::integer=p_bytes)
            THEN RAISE EXCEPTION 'Missing competitive reservation'; END IF;
            result:=gmi.competition_collection_command(
                p_owner,collection.report_id,collection.run_id,'source_dispatch',
                call_key,collection.binding_sha256,collection.plan,NULL);
        ELSE
            measurement:=nullif(current_setting('app.provider_measurement',true),'')::jsonb;
            IF measurement->>'received_bytes' IS DISTINCT FROM p_bytes::text
               OR measurement->>'body_complete' IS DISTINCT FROM 'true'
            THEN RAISE EXCEPTION 'Missing measured response'; END IF;
            PERFORM gmi.competition_collection_command(
                p_owner,collection.report_id,collection.run_id,'source_return',
                call_key,collection.binding_sha256,collection.plan,
                convert_to(measurement::text,'UTF8'));
            result:=gmi.competition_collection_command(
                p_owner,collection.report_id,collection.run_id,'source_settle',
                call_key,collection.binding_sha256,collection.plan,NULL);
        END IF;
        IF NOT EXISTS(SELECT FROM jsonb_array_elements(result->'collection_receipts') e
             WHERE e#>>'{call,call_id}'=call_key AND e->>'state'=
                CASE WHEN p_action='permit' THEN 'dispatched' ELSE 'settled' END)
        THEN RAISE EXCEPTION 'Unconfirmed competition receipt'; END IF;
    END IF;
"""


def discovery(sql: str) -> str:
    sql = replace_once(sql, "cleanup boolean;", "cleanup boolean;" + _LOCAL)
    sql = replace_once(
        sql,
        "    IF p_action IN ('observe','finish','close') THEN",
        """    SELECT * INTO STRICT link FROM gmi.provider_turn_reviews
        WHERE request=p_operation;
    IF p_action IN ('observe','finish','close') THEN""",
    )
    sql = replace_once(
        sql,
        "    IF p_action='permit' THEN\n        PERFORM gmi.source_dispatch_guard",
        """    IF p_action='permit' AND link.source_step='primary' THEN
        PERFORM gmi.source_dispatch_guard""",
    )
    sql = replace_once(
        sql,
        "WHEN 'games' THEN 524288 WHEN 'revoke'",
        """WHEN 'games' THEN CASE WHEN link.use_case='ordinary'
          THEN 262144 ELSE 524288 END WHEN 'revoke'""",
    )
    for anchor in (
        "            UPDATE gmi.research_trial_discovery SET completed=true,",
        "    INSERT INTO gmi.research_trial_discovery(",
    ):
        sql = replace_once(sql, anchor, _MIRROR + anchor)
    return sql
