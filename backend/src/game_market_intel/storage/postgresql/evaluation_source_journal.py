"""Internal append-only evidence for restricted comparison sources.

This is a second fence inside the existing permit transaction. It cannot
allocate a supplier turn, occupy provider quota, activate a sample, or
authorize a network call. No application or operator entry point is granted.
The migration owner must install these definitions with gmi_schema_owner.
"""

from game_market_intel.research_reports.quality_pair.experiment_sources import schedule


# A history request always occupies the last position. Unselected competitor
# profiles leave holes in the fixed plan, never interchangeable calls.
def _values() -> str:
    return ",\n".join(
        f"({i},'{c.provider}',{c.group},'{c.stage}',{c.maximum})"
        for i, c in enumerate(schedule(5), 1)
    )


def _protect(table: str, update: str = "") -> str:
    modify = f", UPDATE ({update})" if update else ""
    return f"""
ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.{table} FROM PUBLIC;
GRANT SELECT, INSERT{modify} ON gmi.{table} TO gmi_auth_function_owner;
CREATE POLICY {table}_internal ON gmi.{table}
    TO gmi_auth_function_owner USING (true) WITH CHECK (true);
"""


def definitions() -> str:
    """The SQL generator accepts no identifiers, plans or values from users."""
    return f"""
CREATE TABLE gmi.evaluation_source_windows (
    sample uuid PRIMARY KEY,
    study uuid NOT NULL,
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id) ON DELETE RESTRICT,
    approval text NOT NULL CHECK(approval ~ '^[0-9a-f]{{64}}$'),
    target text NOT NULL CHECK(target ~ '^[0-9a-f]{{64}}$'),
    opens timestamptz NOT NULL CHECK(isfinite(opens)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>opens
        AND deadline<=opens+interval '3 hours'),
    activated_at timestamptz CHECK(activated_at>=opens AND activated_at<deadline),
    stopped_at timestamptz CHECK(isfinite(stopped_at)),
    UNIQUE(study,target), UNIQUE(approval,target)
);
CREATE UNIQUE INDEX evaluation_one_source_window ON gmi.evaluation_source_windows
    (trial_id) WHERE activated_at IS NOT NULL AND stopped_at IS NULL;
{_protect("evaluation_source_windows", "activated_at, stopped_at")}
CREATE TABLE gmi.evaluation_source_plan (
    sample uuid NOT NULL REFERENCES gmi.evaluation_source_windows(sample),
    slot integer NOT NULL CHECK(slot BETWEEN 1 AND 41),
    binding text NOT NULL CHECK(binding ~ '^[0-9a-f]{{64}}$'),
    PRIMARY KEY(sample,slot),
    UNIQUE(sample,slot,binding)
);
{_protect("evaluation_source_plan")}
CREATE TABLE gmi.evaluation_source_calls (
    permit uuid PRIMARY KEY,
    sample uuid NOT NULL,
    slot integer NOT NULL,
    binding text NOT NULL,
    issued timestamptz NOT NULL CHECK(isfinite(issued)),
    issued_tx xid8 NOT NULL DEFAULT pg_current_xact_id(),
    UNIQUE(sample,slot),
    FOREIGN KEY(sample,slot,binding)
        REFERENCES gmi.evaluation_source_plan(sample,slot,binding)
);
{_protect("evaluation_source_calls")}
CREATE TABLE gmi.evaluation_source_results (
    permit uuid PRIMARY KEY REFERENCES gmi.evaluation_source_calls(permit),
    observed timestamptz NOT NULL CHECK(isfinite(observed)),
    status integer NOT NULL CHECK(status BETWEEN 100 AND 599),
    received integer NOT NULL CHECK(received BETWEEN 0 AND 1048576),
    complete boolean NOT NULL,
    cost_nano bigint NOT NULL CHECK(cost_nano=0)
);
{_protect("evaluation_source_results")}

CREATE FUNCTION gmi.fence_evaluation_source(
    who uuid, study_id uuid, sample_id uuid, approved text, pos integer,
    source_name text, group_no integer, stage_name text, byte_cap integer,
    scope_hash text, permit_id uuid
) RETURNS boolean LANGUAGE plpgsql VOLATILE STRICT PARALLEL UNSAFE
SECURITY INVOKER SET search_path=pg_catalog,gmi,pg_temp AS $fence$
DECLARE
    w gmi.evaluation_source_windows%ROWTYPE;
    t timestamptz;
    cleanup boolean;
    started timestamptz;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed'
    OR NOT EXISTS (SELECT FROM (VALUES
{_values()}
    ) AS v(n,provider,grp,stage,bytes)
      WHERE n=pos AND provider=source_name AND grp=group_no
      AND stage=stage_name AND bytes=byte_cap)
    OR who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
    OR permit_id='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Source position unavailable'; END IF;
    SELECT * INTO STRICT w FROM gmi.evaluation_source_windows
        WHERE sample=sample_id AND owner_id=who AND study=study_id
            AND approval=approved AND activated_at IS NOT NULL FOR UPDATE;
    t:=clock_timestamp();
    cleanup:=stage_name='revoke';
    IF w.activated_at>t OR NOT EXISTS(
        SELECT FROM gmi.evaluation_source_plan
        WHERE sample=sample_id AND slot=pos AND binding=scope_hash)
    THEN RAISE EXCEPTION 'Unbound operation'; END IF;

    IF source_name='igdb' AND stage_name<>'token' THEN
        -- Losing the token observation commit leaves an unknown, even if
        -- the caller still has the token to revoke. Only allow cleanup
        -- against that exact issued slot, never validation or a query.
        SELECT c.issued INTO STRICT started
            FROM gmi.evaluation_source_calls c
            LEFT JOIN gmi.evaluation_source_results r USING(permit)
            WHERE c.sample=sample_id AND c.binding=scope_hash
                AND c.slot=pos-CASE stage_name WHEN 'validate' THEN 1
                    WHEN 'games' THEN 2 ELSE 3 END
                AND ((r.status=200 AND r.complete) OR (cleanup AND r.permit IS NULL));
        IF t>=started+interval '24 seconds'
        THEN RAISE EXCEPTION 'Token group expired'; END IF;
    END IF;

    IF NOT cleanup THEN
        IF w.stopped_at IS NOT NULL OR t>=w.deadline
           OR gmi.private_research_member(who,w.trial_id) IS DISTINCT FROM true
           OR gmi.password_business_guard(who) IS DISTINCT FROM true
           OR gmi.source_provider_unknown(w.trial_id,source_name,sample_id)
                IS DISTINCT FROM false
           OR NOT EXISTS (SELECT FROM gmi.research_trial_sources a
                WHERE a.trial_id=w.trial_id AND a.provider=source_name
                AND a.permission_snapshot @>
                    '{{"overage_exposure":false,"incremental_spend_ceiling":0}}')
           OR EXISTS (
                SELECT FROM gmi.evaluation_source_calls c
                JOIN gmi.evaluation_source_windows prior USING(sample)
                LEFT JOIN gmi.evaluation_source_results r USING(permit)
                WHERE prior.trial_id=w.trial_id AND
                    (r.permit IS NULL OR
                     (c.sample=sample_id AND (NOT r.complete OR r.status<>200)) OR
                     (c.slot IN (4,8,20,24,28,32,36,40)
                         AND (NOT r.complete OR r.status<>200))))
           OR EXISTS (
                SELECT FROM gmi.evaluation_source_calls c
                JOIN gmi.evaluation_source_windows prior USING(sample)
                WHERE prior.trial_id=w.trial_id AND c.sample<>sample_id
                AND c.slot IN (1,5,17,21,25,29,33,37)
                AND NOT EXISTS (
                    SELECT FROM gmi.evaluation_source_calls cleanup_call
                    WHERE cleanup_call.sample=c.sample AND cleanup_call.slot=c.slot+3))
        THEN RAISE EXCEPTION 'Source dispatch unavailable'; END IF;

        -- An exact token must be cleaned up even if validate or games failed.
        -- For all business calls, require preceding phases to have completed.
        IF EXISTS (SELECT FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot=41)
           OR (stage_name='token' AND NOT EXISTS (
                SELECT FROM gmi.evaluation_source_plan
                WHERE sample=sample_id AND slot=pos+3 AND binding=scope_hash))
           OR (stage_name IN ('validate','games') AND EXISTS (
                SELECT FROM gmi.evaluation_source_calls WHERE sample=sample_id
                AND slot=pos+CASE stage_name WHEN 'validate' THEN 2 ELSE 1 END))
           OR (stage_name='games' AND NOT EXISTS (
                SELECT FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot=pos-1 AND binding=scope_hash))
           OR (pos>4 AND (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot<=4)<>4)
           -- The price adapter binds an initially unknown ITAD identity
           -- before the remaining projections can use the complete scope.
           OR (pos BETWEEN 5 AND 13 AND
               (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot BETWEEN 14 AND 16)<>3)
           OR (pos BETWEEN 9 AND 13 AND
               (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot BETWEEN 5 AND 8)<>4)
           OR (pos>16 AND
               (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot<=16)<>16)
           OR (pos>17 AND stage_name='token' AND
                (SELECT count(*) FROM gmi.evaluation_source_calls
                 WHERE sample=sample_id AND slot<pos)<>pos-1)
           OR (pos IN (10,11,12,13,15,16) AND NOT EXISTS (
                SELECT FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot=pos-1 AND binding=scope_hash))
           OR (pos=41 AND NOT EXISTS (
                SELECT FROM gmi.evaluation_source_calls
                WHERE sample=sample_id AND slot=20))
           OR (pos=41 AND (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=sample_id) NOT IN (20,24,28,32,36,40))
           OR (pos=41 AND EXISTS (
                SELECT FROM gmi.evaluation_source_plan p
                WHERE p.sample=sample_id AND p.slot<41 AND NOT EXISTS(
                    SELECT FROM gmi.evaluation_source_calls c
                    WHERE c.sample=p.sample AND c.slot=p.slot)))
        THEN RAISE EXCEPTION 'Missing prerequisite'; END IF;
    END IF;
    INSERT INTO gmi.evaluation_source_calls(permit,sample,slot,binding,issued)
        VALUES(permit_id,sample_id,pos,scope_hash,t);
    RETURN true;
END
$fence$;
REVOKE ALL ON FUNCTION gmi.fence_evaluation_source(
    uuid,uuid,uuid,text,integer,text,integer,text,integer,text,uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.fence_evaluation_source(
    uuid,uuid,uuid,text,integer,text,integer,text,integer,text,uuid
) TO gmi_auth_function_owner;

CREATE FUNCTION gmi.record_evaluation_source(
    who uuid, sample_id uuid, permit_id uuid, http_status integer,
    received_bytes integer, finished boolean, price bigint
) RETURNS boolean LANGUAGE plpgsql VOLATILE STRICT PARALLEL UNSAFE
SECURITY INVOKER SET search_path=pg_catalog,gmi,pg_temp AS $observe$
DECLARE
    cap integer;
BEGIN
    -- Previously issued observations remain attributable after stop/expiry.
    IF who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Unbound observation'; END IF;
    SELECT v.bytes INTO STRICT cap FROM gmi.evaluation_source_calls c
        JOIN gmi.evaluation_source_windows w USING(sample)
        JOIN (VALUES
{_values()}
        ) AS v(n,provider,grp,stage,bytes) ON v.n=c.slot
        WHERE w.owner_id=who AND c.sample=sample_id AND c.permit=permit_id
            AND c.issued<=clock_timestamp();
    IF received_bytes>cap THEN RAISE EXCEPTION 'Source observation too large'; END IF;
    INSERT INTO gmi.evaluation_source_results
        VALUES(permit_id,clock_timestamp(),http_status,received_bytes,finished,price);
    RETURN true;
END
$observe$;
REVOKE ALL ON FUNCTION gmi.record_evaluation_source(
    uuid,uuid,uuid,integer,integer,boolean,bigint
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.record_evaluation_source(
    uuid,uuid,uuid,integer,integer,boolean,bigint
) TO gmi_auth_function_owner;
"""
