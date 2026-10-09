"""SC23 candidate durable source turns; no source quota or remote-state writes.

The queue lock follows policy and the current owner. While holding it, commands
never acquire another owner, trial, allowance or model lock. Activation requires
parent validation by the source permit successor; this queue alone grants no
HTTP permission. Expiration releases capacity, never provider occupations.
"""

# Keep the reviewed SQL literal stable.
# ruff: noqa: E501
TABLES = ("source_schedule_control", "source_schedule_owners", "source_turns")
SIGNATURE = "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)"
DDL = """
CREATE TABLE gmi.source_schedule_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    next_position bigint NOT NULL CHECK(next_position>=0)
);
INSERT INTO gmi.source_schedule_control VALUES(1,0);
CREATE TABLE gmi.source_schedule_owners (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    position bigint NOT NULL CHECK(position>0)
);
CREATE TABLE gmi.source_turns (
    request_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    operation_id uuid NOT NULL,
    purpose text NOT NULL CHECK(purpose IN ('search','prepare','report')),
    provider text NOT NULL CHECK(provider IN ('igdb','wikidata','steam','opencritic','itad')),
    step text NOT NULL CHECK(step IN (
        'primary','alias','igdb','wikidata','steam_store','steam_reviews','opencritic','itad')),
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    state text NOT NULL CHECK(state IN ('waiting','running','finished','cancelled','expired')),
    arrived_at timestamptz NOT NULL CHECK(isfinite(arrived_at)),
    parent_deadline timestamptz NOT NULL CHECK(isfinite(parent_deadline)),
    wait_until timestamptz NOT NULL CHECK(isfinite(wait_until)),
    service_seconds integer NOT NULL CHECK(service_seconds BETWEEN 1 AND 44),
    granted_at timestamptz CHECK(isfinite(granted_at)),
    lease_until timestamptz CHECK(isfinite(lease_until)),
    finished_at timestamptz CHECK(isfinite(finished_at)),
    UNIQUE(operation_id,provider,step),
    CHECK(parent_deadline>=arrived_at AND wait_until>=arrived_at),
    CHECK(wait_until<=parent_deadline-make_interval(secs=>service_seconds)),
    CHECK((granted_at IS NULL)=(lease_until IS NULL)),
    CHECK(lease_until IS NULL OR
        (lease_until=granted_at+make_interval(secs=>service_seconds)
         AND granted_at>=arrived_at AND lease_until<=parent_deadline)),
    CHECK((state IN ('finished','cancelled','expired'))=(finished_at IS NOT NULL)),
    CHECK(state<>'running' OR granted_at IS NOT NULL)
);
CREATE UNIQUE INDEX source_one_provider ON gmi.source_turns(provider) WHERE state='running';
CREATE INDEX source_wait_order ON gmi.source_turns(arrived_at,request_id) WHERE state='waiting';
CREATE INDEX source_owner_occupied ON gmi.source_turns(owner_user_id) WHERE state IN ('waiting','running');
"""

COMMAND = """
CREATE FUNCTION gmi.source_turn_command(
    p_owner uuid,p_request uuid,p_operation uuid,p_provider text,p_purpose text,
    p_step text,p_action text,p_remaining_ms integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $source_turn$
DECLARE item gmi.source_turns%ROWTYPE; candidate uuid; current_time_utc timestamptz;
    duration integer; position_value bigint; rotated uuid; end_at timestamptz;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_request IS NULL OR p_operation IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN ('enter','claim','finish','cancel')
       OR p_provider IS NULL OR p_provider NOT IN ('igdb','wikidata','steam','opencritic','itad')
       OR p_purpose IS NULL OR p_purpose NOT IN ('search','prepare','report')
       OR p_step IS NULL THEN
        RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    -- Completion is exact-proof-bound but needs no new business authority.
    IF p_action IN ('enter','claim')
       AND gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Source scheduling unavailable.'; END IF;
    current_time_utc:=clock_timestamp();
    SELECT * INTO item FROM gmi.source_turns WHERE request_id=p_request;
    IF item.request_id IS NOT NULL AND (
        item.owner_user_id IS DISTINCT FROM p_owner
        OR item.operation_id IS DISTINCT FROM p_operation
        OR item.provider IS DISTINCT FROM p_provider OR item.purpose IS DISTINCT FROM p_purpose
        OR item.step IS DISTINCT FROM p_step
        OR item.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
        OR item.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
        OR item.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),''))
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    -- At most fourteen occupied rows. Never lock their owners or refund usage.
    FOR rotated IN SELECT DISTINCT owner_user_id FROM gmi.source_turns
        WHERE state='running' AND lease_until<=current_time_utc ORDER BY owner_user_id LOOP
        UPDATE gmi.source_schedule_control SET next_position=next_position+1
            WHERE singleton=1 RETURNING next_position INTO position_value;
        UPDATE gmi.source_schedule_owners SET position=position_value WHERE owner_user_id=rotated;
    END LOOP;
    UPDATE gmi.source_turns SET state='expired',finished_at=current_time_utc
        WHERE (state='waiting' AND wait_until<=current_time_utc)
           OR (state='running' AND lease_until<=current_time_utc);
    SELECT * INTO item FROM gmi.source_turns WHERE request_id=p_request;
    IF p_action IN ('finish','cancel') THEN
        IF item.request_id IS NULL THEN RETURN jsonb_build_object('outcome','missing'); END IF;
        IF p_action='finish' AND item.state='waiting' THEN
            RAISE EXCEPTION 'Unstarted source turn cannot finish.'; END IF;
        IF item.state IN ('waiting','running') THEN
            IF item.state='running' THEN
                UPDATE gmi.source_schedule_control SET next_position=next_position+1
                    WHERE singleton=1 RETURNING next_position INTO position_value;
                UPDATE gmi.source_schedule_owners SET position=position_value WHERE owner_user_id=p_owner;
            END IF;
            UPDATE gmi.source_turns SET state=CASE p_action
                WHEN 'finish' THEN 'finished' ELSE 'cancelled' END,
                finished_at=current_time_utc WHERE request_id=p_request;
        END IF;
        RETURN jsonb_build_object('outcome','closed');
    END IF;
    IF p_action='enter' THEN
        IF item.request_id IS NOT NULL OR EXISTS(SELECT 1 FROM gmi.source_turns
            WHERE operation_id=p_operation AND
                ((provider=p_provider AND step=p_step) OR owner_user_id<>p_owner OR purpose<>p_purpose))
        THEN RETURN jsonb_build_object('outcome','source_queue_duplicate'); END IF;
        duration:=CASE
            WHEN p_purpose='report' THEN CASE p_step
                WHEN 'igdb' THEN 24 WHEN 'wikidata' THEN 20 WHEN 'steam_store' THEN 14
                WHEN 'steam_reviews' THEN 44 WHEN 'opencritic' THEN 22 WHEN 'itad' THEN 22 END
            WHEN p_step='primary' THEN CASE p_provider
                WHEN 'igdb' THEN 24 WHEN 'wikidata' THEN 16 WHEN 'steam' THEN 14
                WHEN 'opencritic' THEN 22 WHEN 'itad' THEN 22 END
            WHEN p_provider='wikidata' AND p_step='alias' THEN 16 END;
        IF duration IS NULL OR (p_purpose='search' AND p_provider NOT IN ('igdb','wikidata'))
           OR (p_purpose='report' AND p_provider IS DISTINCT FROM
                CASE WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)
           OR p_remaining_ms IS NULL OR p_remaining_ms>(CASE p_purpose
                WHEN 'prepare' THEN 300000 ELSE 120000 END)
        THEN RAISE EXCEPTION 'Source scheduling scope unavailable.'; END IF;
        IF p_remaining_ms<duration*1000 THEN
            RETURN jsonb_build_object('outcome','source_budget_insufficient'); END IF;
        IF (SELECT count(*) FROM gmi.source_turns WHERE owner_user_id=p_owner
            AND state IN ('waiting','running'))>=6
        THEN RETURN jsonb_build_object('outcome','source_owner_queue_full'); END IF;
        IF (SELECT count(*) FROM gmi.source_turns WHERE state='waiting')>=12
        THEN RETURN jsonb_build_object('outcome','source_queue_full'); END IF;
        IF NOT EXISTS(SELECT 1 FROM gmi.source_turns WHERE owner_user_id=p_owner
            AND state IN ('waiting','running')) THEN
            UPDATE gmi.source_schedule_control SET next_position=next_position+1
                WHERE singleton=1 RETURNING next_position INTO position_value;
            INSERT INTO gmi.source_schedule_owners VALUES(p_owner,position_value)
                ON CONFLICT(owner_user_id) DO UPDATE SET position=EXCLUDED.position;
        END IF;
        end_at:=current_time_utc+make_interval(secs=>p_remaining_ms/1000.0);
        INSERT INTO gmi.source_turns(request_id,owner_user_id,operation_id,purpose,provider,step,
            session_id,credential_digest,session_policy,state,arrived_at,parent_deadline,
            wait_until,service_seconds)
        VALUES(p_request,p_owner,p_operation,p_purpose,p_provider,p_step,
            NULLIF(current_setting('app.password_session_id',true),'')::uuid,
            decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
            NULLIF(current_setting('app.password_policy_version',true),''),
            'waiting',current_time_utc,end_at,
            least(current_time_utc+interval '90 seconds',end_at-make_interval(secs=>duration)),duration);
        SELECT * INTO item FROM gmi.source_turns WHERE request_id=p_request;
    END IF;
    IF item.request_id IS NULL OR item.state NOT IN ('waiting','running')
    THEN RETURN jsonb_build_object('outcome','source_wait_expired'); END IF;
    IF item.state='running' THEN
        RETURN jsonb_build_object('outcome','running','remaining_ms',
            floor(extract(epoch FROM item.lease_until-current_time_utc)*1000)::integer);
    END IF;
    SELECT q.request_id INTO candidate FROM gmi.source_turns q
        JOIN gmi.source_schedule_owners o USING(owner_user_id)
        WHERE q.state='waiting' AND q.wait_until>current_time_utc
            AND NOT EXISTS(SELECT 1 FROM gmi.source_turns a
                WHERE a.state='running' AND a.provider=q.provider)
        ORDER BY EXISTS(SELECT 1 FROM gmi.source_turns a
            WHERE a.state='running' AND a.owner_user_id=q.owner_user_id),
            o.position,q.arrived_at,q.request_id LIMIT 1;
    IF candidate IS DISTINCT FROM p_request
       OR (SELECT count(*) FROM gmi.source_turns WHERE state='running')>=2
    THEN RETURN jsonb_build_object('outcome','waiting'); END IF;
    UPDATE gmi.source_turns SET state='running',granted_at=current_time_utc,
        lease_until=current_time_utc+make_interval(secs=>service_seconds)
        WHERE request_id=p_request;
    RETURN jsonb_build_object('outcome','running','remaining_ms',item.service_seconds*1000);
END;
$source_turn$;
"""


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for table in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
                f"GRANT SELECT,INSERT,UPDATE ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY {table}_functions ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
                f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime",
                f"CREATE POLICY {table}_operator ON gmi.{table} "
                "FOR SELECT TO gmi_operator_runtime USING(true)",
            )
        )
    return tuple(statements)
