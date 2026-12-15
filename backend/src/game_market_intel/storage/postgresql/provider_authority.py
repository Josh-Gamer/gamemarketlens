"""SC129. Revocable scope for automatic, metered discovery turns only.

A trusted operator checks the independent opinions and owner decision before
installing one bounded scope. Registration cannot approve itself. Every turn
consumes an allowance even when a worker stops before dispatch.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO

INSTALL = (
    "provider_scope_install(uuid,text,uuid,uuid,text,text,text,text,text,text,"
    "timestamptz,timestamptz,integer[],integer,text,integer)"
)
REVOKE = "provider_scope_revoke(uuid,text,text)"


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_scopes (
    execution_permit text PRIMARY KEY,
    request uuid NOT NULL UNIQUE,
    origin uuid NOT NULL REFERENCES gmi.evaluation_source_calls(permit),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    application text NOT NULL,
    deployment text NOT NULL CHECK(deployment ~ '^[a-f0-9]{{40}}$'
        AND deployment<>repeat('0',40)),
    security_review text NOT NULL UNIQUE,
    compatibility_review text NOT NULL UNIQUE,
    risk_decision text NOT NULL UNIQUE,
    isolation text NOT NULL UNIQUE,
    starts timestamptz NOT NULL CHECK(isfinite(starts)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>starts),
    period_seconds integer NOT NULL CHECK(period_seconds>0),
    purpose text NOT NULL CHECK(purpose IN ('exact','name') OR (
        purpose LIKE 'product:%' AND length(purpose)<=90
        AND cardinality(string_to_array(substr(purpose,9),',')) BETWEEN 1 AND 7
        AND string_to_array(substr(purpose,9),',') <@ ARRAY[
            'name','identity','profile','image','discovery','reference','ordinary'])),
    subjects integer[] NOT NULL CHECK((purpose<>'exact')=(cardinality(subjects)=0)),
    turns integer NOT NULL CHECK(turns>0),
    actor text NOT NULL,
    created timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("provider_scopes")}
CREATE TABLE gmi.provider_scope_stops (
    execution_permit text PRIMARY KEY REFERENCES gmi.provider_scopes(execution_permit),
    request uuid NOT NULL UNIQUE,
    proof text NOT NULL UNIQUE CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
{_protect("provider_scope_stops")}
"""


def control() -> str:
    return f"""
CREATE FUNCTION gmi.provider_scope_install(
    p_request uuid,p_execution text,p_origin uuid,p_owner uuid,
    p_app text,p_build text,
    p_security text,p_compatibility text,p_risk text,p_isolation text,
    p_start timestamptz,p_end timestamptz,p_subjects integer[],p_turns integer,
    p_purpose text,p_period integer)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $scope$
DECLARE pins text[];
BEGIN
{OPERATOR_GUARD}
{FENCE}
    pins:=ARRAY[p_security,p_compatibility,p_risk,p_execution,p_isolation];
    IF p_request=p_origin OR EXISTS (SELECT FROM gmi.provider_scope_stops
         WHERE request=p_request)
       OR (SELECT count(DISTINCT v) FROM unnest(pins || ARRAY[p_app]) a(v)
        WHERE v ~ '{PIN}' AND v<>'{ZERO}')<>6
       OR (p_purpose='exact' AND (array_ndims(p_subjects)<>1
           OR cardinality(p_subjects) NOT BETWEEN 1 AND 64
           OR p_turns>cardinality(p_subjects)))
       OR (p_purpose<>'exact' AND cardinality(p_subjects)<>0)
       OR (p_purpose LIKE 'product:%' AND substr(p_purpose,9) IS DISTINCT FROM
           (SELECT string_agg(DISTINCT v COLLATE "C",',' ORDER BY v COLLATE "C")
            FROM unnest(string_to_array(substr(p_purpose,9),',')) u(v)))
       OR (SELECT count(DISTINCT v) FROM unnest(p_subjects) a(v)
           WHERE v>0)<>cardinality(p_subjects)
       OR p_end<=clock_timestamp() OR p_start>clock_timestamp()
       OR NOT EXISTS (SELECT FROM gmi.lookup_orders o
          JOIN gmi.lookup_facts f USING(request)
          WHERE o.application=p_app AND o.origin=p_origin AND o.owner_id=p_owner
            AND f.stage='closed' AND f.recorded<=p_start
            AND NOT pins && ARRAY[o.clearance,o.assignment,o.operation,
                                  o.executor,o.custodian,o.history,o.mandate])
       OR EXISTS (SELECT FROM gmi.provider_scopes a
          LEFT JOIN gmi.provider_scope_stops x USING(execution_permit)
          WHERE pins && ARRAY[a.security_review,a.compatibility_review,
                              a.risk_decision,a.execution_permit,a.isolation]
             OR (a.application=p_app AND a.deadline>p_start AND
                 (x.recorded IS NULL OR x.recorded>p_start)))
    THEN RAISE EXCEPTION 'Unavailable discovery scope'; END IF;
    INSERT INTO gmi.provider_scopes(
      execution_permit,origin,owner_id,application,deployment,security_review,
      compatibility_review,risk_decision,isolation,starts,deadline,subjects,turns,
      purpose,period_seconds,request,actor)
    VALUES(p_execution,p_origin,p_owner,p_app,p_build,p_security,p_compatibility,
      p_risk,p_isolation,p_start,p_end,p_subjects,p_turns,p_purpose,p_period,
      p_request,encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    RETURN true;
END
$scope$;
REVOKE ALL ON FUNCTION gmi.{INSTALL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{INSTALL} TO gmi_operator_runtime;

CREATE FUNCTION gmi.provider_scope_revoke(p_request uuid,p_execution text,p_proof text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $stop$
BEGIN
{OPERATOR_GUARD}
{FENCE}
    IF EXISTS (SELECT FROM gmi.provider_scopes WHERE request=p_request)
    THEN RAISE EXCEPTION 'Replayed scope command'; END IF;
    INSERT INTO gmi.provider_scope_stops(execution_permit,proof,request,actor)
    VALUES(p_execution,p_proof,p_request,
      encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    RETURN true;
END
$stop$;
REVOKE ALL ON FUNCTION gmi.{REVOKE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{REVOKE} TO gmi_operator_runtime;
"""


# Used by the service role. Authorization of the policy itself stays separate.
ADMIT = """
    IF p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR NOT EXISTS (
         SELECT FROM gmi.provider_scopes a
         WHERE a.execution_permit=p_execution AND a.origin=p_origin
           AND a.application=p_app AND a.owner_id=p_owner AND a.deployment=p_build
           AND a.security_review=p_security AND a.compatibility_review=p_compatibility
           AND a.risk_decision=p_risk AND a.isolation=p_isolation
           AND a.starts<=p_approved AND p_until<=a.deadline
           AND p_until<=date_bin(make_interval(secs=>a.period_seconds),
                 p_approved,a.starts)+make_interval(secs=>a.period_seconds)
           AND ((a.purpose='exact' AND p_subject=ANY(a.subjects)
                 AND current_setting('app.provider_use',true)='exact')
             OR (a.purpose='name' AND p_subject IS NULL
                 AND current_setting('app.provider_use',true)='name')
             OR (a.purpose LIKE 'product:%' AND
                 current_setting('app.provider_use',true)=ANY(
                     string_to_array(substr(a.purpose,9),','))
                 AND (current_setting('app.provider_use',true)='name')
                     = (p_subject IS NULL)))
           AND a.inserted_xid<>pg_current_xact_id()
           AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops
                           WHERE execution_permit=p_execution)
           AND a.turns>(SELECT count(*) FROM gmi.provider_turn_reviews
                        WHERE execution_permit=p_execution))
    THEN RAISE EXCEPTION 'No current discovery scope'; END IF;
    SELECT o.request INTO STRICT p_previous FROM (
        SELECT request FROM gmi.lookup_orders WHERE application=p_app
        UNION ALL
        SELECT request FROM gmi.provider_turn_orders WHERE application=p_app
    ) o WHERE NOT EXISTS (
        SELECT FROM gmi.provider_turn_reviews r WHERE r.previous=o.request);
"""
