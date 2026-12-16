"""SC132. Link zero-cost product scopes to a single, non-renewing decision.

A fresh deployment needs fresh technical opinions and a new, short isolation
interval. It does not obtain another customer allowance. The operator must
enrol the existing SC129 scope in the same transaction. The paid workflow is
excluded until it has enforceable metering outside the IGDB call chain too.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO

ENROL = (
    "provider_enrol(uuid,text,text,text,text,timestamptz,timestamptz,"
    "timestamptz,integer)"
)
WITHDRAW = "provider_end_decision(uuid,text,text)"


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_intervals (
    execution_permit text PRIMARY KEY REFERENCES gmi.provider_scopes,
    decision text NOT NULL CHECK(decision ~ '{PIN}' AND decision<>'{ZERO}'),
    cycle integer NOT NULL CHECK(cycle BETWEEN 1 AND 3),
    study text NOT NULL CHECK(study ~ '{PIN}' AND study<>'{ZERO}'),
    gap text NOT NULL CHECK(gap ~ '{PIN}' AND gap<>'{ZERO}'),
    accepted timestamptz NOT NULL CHECK(isfinite(accepted)),
    sealed timestamptz NOT NULL CHECK(isfinite(sealed) AND sealed>=accepted),
    ends timestamptz NOT NULL CHECK(isfinite(ends) AND ends>sealed
        AND ends<=accepted+interval '336 hours' AND ends<=sealed+interval '168 hours'),
    actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE(decision,cycle)
);
{_protect("provider_intervals")}
CREATE TABLE gmi.provider_decision_stops (
    decision text PRIMARY KEY,
    command_id uuid NOT NULL UNIQUE,
    proof text NOT NULL UNIQUE CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
{_protect("provider_decision_stops")}
"""


def control() -> str:
    return f"""
CREATE FUNCTION gmi.provider_enrol(
    p_request uuid,p_scope text,p_decision text,p_study text,p_gap text,
    p_accepted timestamptz,
    p_sealed timestamptz,p_ends timestamptz,p_cycle integer)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $enrol$
DECLARE a gmi.provider_scopes%ROWTYPE;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    SELECT * INTO STRICT a FROM gmi.provider_scopes s
      WHERE s.execution_permit=p_scope AND s.request=p_request
        AND s.inserted_xid=pg_current_xact_id()
        AND s.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
        AND s.purpose LIKE 'product:%'
        AND string_to_array(substr(s.purpose,9),',')
            <@ ARRAY['name','identity','profile','image']
        AND s.period_seconds BETWEEN 1 AND 600 AND s.turns<=17
        AND p_sealed<=s.starts AND s.deadline<=p_ends
        AND s.deadline<=s.starts+interval '3 hours'
        AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops x
                        WHERE x.execution_permit=p_scope);
    IF (SELECT count(DISTINCT v) FROM unnest(ARRAY[
           p_decision,p_gap,p_study,p_scope,a.application,a.security_review,
           a.compatibility_review,a.isolation,a.risk_decision]) t(v))<>9
       OR EXISTS (SELECT FROM gmi.provider_decision_stops WHERE decision=p_decision)
       OR p_cycle<>1+(SELECT count(*) FROM gmi.provider_intervals
                       WHERE decision=p_decision)
       OR EXISTS (
         SELECT FROM gmi.provider_intervals i JOIN gmi.provider_scopes s
           USING(execution_permit)
         LEFT JOIN gmi.provider_scope_stops stop USING(execution_permit)
         WHERE i.decision=p_decision AND (
             i.actor<>a.actor OR
             (i.study,i.gap,i.accepted,i.sealed,i.ends,s.origin,s.application,s.owner_id)
               IS DISTINCT FROM (p_study,p_gap,p_accepted,p_sealed,p_ends,
                                  a.origin,a.application,a.owner_id)
             OR stop.recorded IS NULL OR stop.recorded>a.starts))
    THEN RAISE EXCEPTION 'Unbound product decision'; END IF;
    INSERT INTO gmi.provider_intervals(execution_permit,decision,cycle,study,gap,
                                      accepted,sealed,ends,actor)
    VALUES(p_scope,p_decision,p_cycle,p_study,p_gap,p_accepted,p_sealed,p_ends,a.actor);
    RETURN true;
END
$enrol$;
REVOKE ALL ON FUNCTION gmi.{ENROL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENROL} TO gmi_operator_runtime;

CREATE FUNCTION gmi.provider_end_decision(p_request uuid,p_decision text,p_proof text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $end$
DECLARE current_scope text;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    SELECT execution_permit INTO STRICT current_scope FROM gmi.provider_intervals
        WHERE decision=p_decision ORDER BY cycle DESC LIMIT 1;
    IF NOT EXISTS (SELECT FROM gmi.provider_scope_stops
                   WHERE execution_permit=current_scope)
    THEN PERFORM gmi.provider_scope_revoke(p_request,current_scope,p_proof); END IF;
    INSERT INTO gmi.provider_decision_stops(decision,command_id,proof,actor)
    VALUES(p_decision,p_request,p_proof,
           encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));
    RETURN true;
END
$end$;
REVOKE ALL ON FUNCTION gmi.{WITHDRAW} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{WITHDRAW} TO gmi_operator_runtime;
"""
