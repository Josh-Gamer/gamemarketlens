"""SC133. Two independent internal clocks, with no supplier credit or access."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_schedule import groups
from game_market_intel.storage.postgresql.evaluation_source_journal import (
    _protect,
)
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO

ENROL = (
    "provider_disposition_install(uuid,text,text,text,timestamptz,"
    "timestamptz,text,text,text,text,text,text)"
)
STOP = "provider_disposition_stop(uuid,text,text)"
READ = "read_provider_disposition(uuid)"
WORK = "provider_disposition_due(text,timestamptz)"
CHECK = "provider_disposition_status()"

# Never take the business lock for an administrative read. Rule decisions,
# withdrawals and due actions serialize on a separate transaction lock.
_SERIAL = """
    IF current_setting('transaction_isolation')<>'read committed'
       OR current_setting('transaction_read_only')<>'off'
    THEN RAISE EXCEPTION 'Disposition transaction unavailable'; END IF;
    PERFORM pg_advisory_xact_lock(18413,17);
"""


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_dispositions (
    kind text PRIMARY KEY CHECK(kind IN ('discovery','study')),
    command_id uuid NOT NULL UNIQUE,
    permit_hash text NOT NULL UNIQUE,
    evidence text NOT NULL UNIQUE,
    dispatched timestamptz NOT NULL CHECK(isfinite(dispatched)),
    started timestamptz NOT NULL CHECK(isfinite(started) AND started>=dispatched),
    basis text NOT NULL CHECK(basis IN ('first-anomaly','latest-issue')),
    mandate text NOT NULL,
    timing text NOT NULL,
    safety text NOT NULL,
    compatibility text NOT NULL,
    controls text NOT NULL,
    actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(recorded>=started),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("provider_dispositions")}
CREATE TABLE gmi.provider_disposition_stops (
    kind text PRIMARY KEY CHECK(kind IN ('discovery','study','all-dispositions')),
    command_id uuid NOT NULL UNIQUE,
    proof text NOT NULL UNIQUE CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
{_protect("provider_disposition_stops")}
CREATE TABLE gmi.provider_disposition_events (
    kind text NOT NULL REFERENCES gmi.provider_dispositions,
    node integer NOT NULL CHECK(node IN (60,90)),
    prior text NOT NULL,
    phase text NOT NULL,
    ended integer NOT NULL,
    CHECK((node=60 AND prior='pending' AND phase='reviewed' AND ended=0)
       OR (node=90 AND prior='reviewed' AND phase='retired' AND ended=1)),
    rule_id uuid NOT NULL REFERENCES gmi.provider_dispositions(command_id),
    proof text NOT NULL UNIQUE CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(kind,node)
);
{_protect("provider_disposition_events")}
"""


def control() -> str:
    return f"""
CREATE FUNCTION gmi.provider_disposition_install(
    p_request uuid,p_kind text,p_permit text,p_evidence text,p_dispatched timestamptz,
    p_started timestamptz,p_basis text,p_mandate text,p_timing text,
    p_safety text,p_compatibility text,p_controls text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $install$
BEGIN
{OPERATOR_GUARD}
{_SERIAL}
    IF (SELECT count(DISTINCT h) FROM unnest(ARRAY[
            p_permit,p_evidence,p_mandate,p_timing,p_safety,p_compatibility,
            p_controls]) h WHERE h ~ '{PIN}' AND h<>'{ZERO}')<>7
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR (p_basis='first-anomaly' AND p_started<=p_dispatched)
       OR EXISTS (SELECT FROM gmi.provider_disposition_stops
                  WHERE kind IN (p_kind,'all-dispositions') OR command_id=p_request)
       OR gmi.provider_disposition_match(p_kind,p_permit,p_evidence,
                  p_dispatched,p_started,p_basis) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Disposition mandate unavailable'; END IF;
    INSERT INTO gmi.provider_dispositions(
        kind,command_id,permit_hash,evidence,dispatched,started,basis,
        mandate,timing,safety,compatibility,controls,actor)
    VALUES(p_kind,p_request,p_permit,p_evidence,p_dispatched,p_started,p_basis,
           p_mandate,p_timing,p_safety,p_compatibility,p_controls,
           encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    RETURN true;
END
$install$;
REVOKE ALL ON FUNCTION gmi.{ENROL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENROL} TO gmi_operator_runtime;

CREATE FUNCTION gmi.provider_disposition_stop(
    p_request uuid,p_kind text,p_proof text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $stop$
BEGIN
{OPERATOR_GUARD}
{_SERIAL}
    IF p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR EXISTS(SELECT FROM gmi.provider_dispositions WHERE command_id=p_request)
    THEN RAISE EXCEPTION 'Duplicate disposition command'; END IF;
    INSERT INTO gmi.provider_disposition_stops(kind,command_id,proof,actor)
    VALUES(p_kind,p_request,p_proof,
           encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    RETURN true;
END
$stop$;
REVOKE ALL ON FUNCTION gmi.{STOP} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{STOP} TO gmi_operator_runtime;
"""


def verification() -> str:
    """Match each opening directly. The other case's age or decision is irrelevant."""
    return """
CREATE FUNCTION gmi.provider_disposition_match(
    p_kind text,p_permit text,p_evidence text,p_dispatched timestamptz,
    p_started timestamptz,p_basis text)
RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $source$
    SELECT CASE WHEN p_kind='discovery' THEN EXISTS (
        SELECT FROM gmi.research_trial_discovery d
        JOIN gmi.research_trial_discovery_runs r USING(operation_id,trial_id)
        JOIN gmi.discovery_recovery_receipts x USING(operation_id)
        WHERE encode(sha256(convert_to(d.permit_id::text,'UTF8')),'hex')=p_permit
          AND d.provider='igdb' AND d.request_key='token'
          AND d.dispatched_at=p_dispatched AND d.completed AND NOT d.response_observed
          AND d.received_bytes IS NULL AND r.failed AND r.closed
          AND r.admitted_at<=d.dispatched_at AND d.dispatched_at<=x.recorded_at
          AND (p_basis='latest-issue' OR p_started<=x.recorded_at)
          AND x.residual='token_cleanup_unproven' AND x.snapshot_sha256=p_evidence
          AND x.snapshot @> jsonb_build_object(
             'version','discovery-recovery-snapshot-v1','trial_id',r.trial_id,
             'operation_id',r.operation_id,'closed',true,'failed',true,'permits',
             jsonb_build_array(jsonb_build_object('permit_id',d.permit_id,
                 'provider','igdb','request_key','token','completed',true,
                 'response_observed',false,'received_bytes',NULL,
                 'maximum_bytes',d.maximum_bytes,
                 'dispatched_at_us',
                 floor(extract(epoch FROM p_dispatched)*1000000)::bigint)))
          AND NOT EXISTS (SELECT FROM gmi.research_trial_discovery j
                  WHERE j.operation_id=r.operation_id AND j.provider='igdb'
                    AND j.permit_id<>d.permit_id))
    WHEN p_kind='study' THEN EXISTS (
        SELECT FROM gmi.evaluation_source_calls c
        JOIN gmi.evaluation_source_windows w USING(sample)
        JOIN gmi.lookup_orders o ON o.origin=c.permit AND o.owner_id=w.owner_id
        WHERE encode(sha256(convert_to('["source-permit","'||c.permit::text||'"]',
                      'UTF8')),'hex')=p_permit
          AND c.issued=p_dispatched AND c.slot=17 AND o.history=p_evidence
          AND c.issued BETWEEN w.activated_at AND w.stopped_at
          AND (p_basis='latest-issue' OR p_started<=w.stopped_at)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_results
                          WHERE permit=c.permit)
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls
                          WHERE sample=c.sample AND slot BETWEEN 18 AND 20))
    ELSE false END
$source$;
REVOKE ALL ON FUNCTION gmi.provider_disposition_match(
    text,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
"""


def protection() -> str:
    """A live check, not a customer grant, lookup authority or free slot."""
    return f"""
CREATE FUNCTION gmi.provider_disposition_safe(
    p_kind text,p_chain_only boolean DEFAULT false)
RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $safe$
    SELECT EXISTS(
        SELECT FROM gmi.provider_dispositions p
        WHERE p.kind=p_kind AND gmi.provider_disposition_match(
            p.kind,p.permit_hash,p.evidence,p.dispatched,p.started,p.basis)
        AND NOT EXISTS(
            SELECT FROM gmi.provider_disposition_events e
            LEFT JOIN gmi.provider_disposition_events prev
                ON prev.kind=e.kind AND prev.node=60 AND e.node=90
            WHERE e.kind=p.kind AND (
                e.rule_id<>p.command_id
                OR e.recorded<p.recorded OR e.recorded>clock_timestamp()
                OR e.recorded<p.started+make_interval(days=>e.node)+interval '1 second'
                OR (e.node=90 AND (prev.recorded IS NULL OR prev.recorded>e.recorded))
                OR e.proof IS DISTINCT FROM encode(sha256(convert_to(jsonb_build_array(
                   'internal-disposition-v1',to_jsonb(p),e.node,e.recorded,
                   CASE WHEN e.node=60 THEN p.mandate ELSE prev.proof END)::text,
                   'UTF8')),'hex')))
        AND (p_chain_only OR (
            NOT EXISTS(
            SELECT FROM gmi.research_trial_discovery d
            WHERE d.provider='igdb' AND d.request_key='token'
              AND NOT EXISTS(
                  SELECT FROM gmi.research_trial_discovery r
                  WHERE r.operation_id=d.operation_id AND r.provider='igdb'
                    AND r.request_key='revoke' AND r.completed AND r.response_observed
                    AND (d.dispatched_at < (
                             SELECT min(recorded) FROM gmi.provider_dispositions)
                         OR EXISTS(SELECT FROM gmi.provider_turn_facts f
                                   WHERE f.permit=d.permit_id AND f.stage='issuing')
                         OR EXISTS(SELECT FROM gmi.lookup_facts f
                                   WHERE f.permit=d.permit_id AND f.stage='issuing')))
              AND NOT EXISTS(SELECT FROM gmi.provider_dispositions known
                  WHERE known.kind='discovery' AND known.dispatched=d.dispatched_at
                    AND known.permit_hash=encode(sha256(convert_to(
                        d.permit_id::text,'UTF8')),'hex')))
        AND NOT EXISTS(
            SELECT FROM gmi.provider_turn_facts start
            WHERE start.stage='issuing' AND (
                (SELECT count(*) FROM gmi.provider_turn_facts stop
                 WHERE stop.request=start.request
                   AND stop.stage IN ('revoked','destroyed'))<>2
                OR NOT EXISTS(SELECT FROM gmi.provider_turn_cells cell
                          WHERE cell.request=start.request AND cell.envelope IS NULL)))
        AND NOT EXISTS(
            SELECT FROM gmi.lookup_facts start
            WHERE start.stage='issuing' AND (
                (SELECT count(*) FROM gmi.lookup_facts stop
                 WHERE stop.request=start.request
                   AND stop.stage IN ('revoked','destroyed'))<>2
                OR NOT EXISTS(SELECT FROM gmi.lookup_cells cell
                          WHERE cell.request=start.request AND cell.envelope IS NULL)))
        AND NOT EXISTS(
            SELECT FROM gmi.evaluation_source_calls e
            JOIN (VALUES {groups()}) g(first_pos,last_pos,provider,seconds)
              ON e.slot=g.first_pos AND g.provider='igdb'
            WHERE NOT EXISTS(SELECT FROM gmi.evaluation_source_calls z
                  JOIN gmi.evaluation_source_results y USING(permit)
                  WHERE z.sample=e.sample AND z.slot=g.last_pos AND y.complete
                    AND y.status=200)
              AND NOT EXISTS(SELECT FROM gmi.provider_dispositions known
                  WHERE known.kind='study' AND known.dispatched=e.issued
                    AND known.permit_hash=encode(sha256(convert_to(
                       '["source-permit","'||e.permit::text||'"]','UTF8')),'hex')))
        ))
    )
$safe$;
REVOKE ALL ON FUNCTION gmi.provider_disposition_safe(text,boolean) FROM PUBLIC;
"""


def scheduled() -> str:
    return f"""
CREATE FUNCTION gmi.provider_disposition_due(p_snapshot text,p_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $due$
DECLARE p gmi.provider_dispositions%ROWTYPE;
        n integer;
        written integer:=0;
        now_at timestamptz;
        chain text;
BEGIN
{_SERIAL}
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM 1 FROM gmi.research_trial_sources
        WHERE provider='igdb' ORDER BY trial_id FOR UPDATE;
    PERFORM 1 FROM gmi.evaluation_source_windows
        WHERE stopped_at IS NULL ORDER BY sample FOR UPDATE;
    IF abs(extract(epoch FROM clock_timestamp()-statement_timestamp()))>1
       OR p_at IS NULL OR NOT isfinite(p_at) OR p_at>statement_timestamp()
       OR p_at<statement_timestamp()-interval '5 seconds'
       OR (gmi.provider_disposition_status()->>'watermark') IS DISTINCT FROM p_snapshot
       OR p_snapshot IS NULL
    THEN RAISE EXCEPTION 'Stale disposition tick'; END IF;
    FOR p IN SELECT * FROM gmi.provider_dispositions ORDER BY kind LOOP
        IF p.inserted_xid=pg_current_xact_id() OR EXISTS(
            SELECT FROM gmi.provider_disposition_stops
            WHERE kind IN (p.kind,'all-dispositions'))
        THEN CONTINUE; END IF;
        FOREACH n IN ARRAY ARRAY[60,90] LOOP
            IF EXISTS(SELECT FROM gmi.provider_disposition_events
                      WHERE kind=p.kind AND node=n)
            THEN CONTINUE; END IF;
            now_at:=clock_timestamp();
            EXIT WHEN least(now_at,p_at) <
                      p.started + make_interval(days=>n) + interval '1 second'
                  OR gmi.provider_disposition_safe(p.kind) IS DISTINCT FROM true;
            chain:=CASE WHEN n=60 THEN p.mandate ELSE (
                  SELECT proof FROM gmi.provider_disposition_events
                  WHERE kind=p.kind AND node=60 AND rule_id=p.command_id
                    AND recorded<=now_at) END;
            IF chain IS NULL THEN RAISE EXCEPTION 'Missing disposition link'; END IF;
            INSERT INTO gmi.provider_disposition_events(
                kind,node,prior,phase,ended,rule_id,recorded,proof)
            VALUES(p.kind,n,CASE WHEN n=60 THEN 'pending' ELSE 'reviewed' END,
                CASE WHEN n=60 THEN 'reviewed' ELSE 'retired' END,
                CASE WHEN n=60 THEN 0 ELSE 1 END,p.command_id,now_at,
                encode(sha256(convert_to(jsonb_build_array(
                    'internal-disposition-v1',to_jsonb(p),n,now_at,chain)::text,
                    'UTF8')),'hex'));
            written:=written+1;
        END LOOP;
    END LOOP;
    chain:=gmi.provider_disposition_status()->>'watermark';
    IF chain IS NULL OR (written>0 AND chain=p_snapshot)
    THEN RAISE EXCEPTION 'Disposition chain unavailable'; END IF;
    RETURN jsonb_build_object('written',written,'watermark',chain);
END
$due$;
REVOKE ALL ON FUNCTION gmi.{WORK} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{WORK} TO gmi_authenticated_runtime;
"""


def reporting() -> str:
    return f"""
CREATE FUNCTION gmi.provider_disposition_overview()
RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $summary$
    SELECT CASE WHEN bool_and(gmi.provider_disposition_safe(p.kind,true)) IS FALSE
        THEN NULL ELSE coalesce(jsonb_agg(jsonb_build_object(
        'kind',p.kind,'started',p.started,
        'next_at',CASE WHEN e.entries=0 THEN p.started+interval '60 days'
                       WHEN e.entries=1 THEN p.started+interval '90 days' END,
        'phase',CASE e.entries WHEN 0 THEN 'pending' WHEN 1 THEN 'reviewed'
                      ELSE 'retired' END,
        'revoked',EXISTS(SELECT FROM gmi.provider_disposition_stops
                        WHERE kind IN (p.kind,'all-dispositions')),
        'held',gmi.provider_disposition_safe(p.kind) IS DISTINCT FROM true,
        'entries',e.entries,'changed',e.changed) ORDER BY p.kind),'[]'::jsonb) END
    FROM gmi.provider_dispositions p CROSS JOIN LATERAL (
        SELECT count(*) entries,max(recorded) changed
        FROM gmi.provider_disposition_events WHERE kind=p.kind
    ) e
$summary$;
REVOKE ALL ON FUNCTION gmi.provider_disposition_overview() FROM PUBLIC;

CREATE FUNCTION gmi.{CHECK}
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $status$
    SELECT jsonb_build_object('at',statement_timestamp(),
        'watermark',encode(sha256(convert_to(jsonb_build_array(
            r,(SELECT jsonb_agg(to_jsonb(a) ORDER BY kind)
                 FROM gmi.provider_dispositions a),
              (SELECT jsonb_agg(to_jsonb(z) ORDER BY kind)
                 FROM gmi.provider_disposition_stops z),
              (SELECT jsonb_agg(to_jsonb(e) ORDER BY kind,node)
                 FROM gmi.provider_disposition_events e))::text,'UTF8')),'hex'),
        'entries',(SELECT count(*) FROM gmi.provider_disposition_events),
        'due',EXISTS(SELECT FROM jsonb_array_elements(r) x
                      WHERE (x->>'next_at')::timestamptz+interval '1 second'
                               <=statement_timestamp()
                        AND NOT (x->>'revoked')::boolean AND NOT (x->>'held')::boolean),
        'held',EXISTS(SELECT FROM jsonb_array_elements(r) x
                      WHERE NOT (x->>'revoked')::boolean AND (x->>'held')::boolean),
        'next_at',(SELECT min((x->>'next_at')::timestamptz)
                    FROM jsonb_array_elements(r) x
                    WHERE NOT (x->>'revoked')::boolean AND NOT (x->>'held')::boolean))
    FROM (SELECT gmi.provider_disposition_overview() r) panel WHERE r IS NOT NULL
$status$;
REVOKE ALL ON FUNCTION gmi.{CHECK} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CHECK} TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.read_provider_disposition(p_actor uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $admin$
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    RETURN gmi.provider_disposition_overview();
END
$admin$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_administration_runtime;
"""
