"""SC130. Operator observations for an ordered name grant. No table access.

Install the first observation in the scope transaction. Every draw commits
before either supplier can start. Neither missing results nor a lost commit
acknowledgement release an ordinal. The original SC129 order/cleanup ledger
remains authoritative for IGDB, and the paired parent only owns Wikidata.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_gateway import FENCE
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

OFFER = "provider_search_offer(uuid,text,integer,uuid,text,text,text)"
CLAIM = "provider_search_claim(uuid,uuid,text,text,uuid,uuid,text,boolean)"


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_search_observations (
    command_id uuid NOT NULL UNIQUE,
    execution_permit text REFERENCES gmi.provider_scopes(execution_permit),
    ordinal integer CHECK(ordinal IN (1,2)),
    previous uuid NOT NULL,
    previous_proof text NOT NULL CHECK(previous_proof ~ '{PIN}'),
    name_pin text NOT NULL CHECK(name_pin ~ '{PIN}' AND name_pin<>'{ZERO}'),
    observation text NOT NULL UNIQUE CHECK(observation ~ '{PIN}'),
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>approved
        AND expires<=approved+interval '10 minutes'),
    witness text NOT NULL CHECK(octet_length(witness) BETWEEN 1 AND 98304),
    actor text NOT NULL,
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(execution_permit,ordinal),
    UNIQUE(execution_permit,name_pin),
    UNIQUE(execution_permit,previous)
);
{_protect("provider_search_observations")}
CREATE TABLE gmi.provider_search_claims (
    execution_permit text,
    ordinal integer,
    parent uuid NOT NULL UNIQUE REFERENCES gmi.research_trial_discovery_runs,
    request uuid NOT NULL UNIQUE CHECK(parent<>request),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    claimed timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(execution_permit,ordinal),
    FOREIGN KEY(execution_permit,ordinal) REFERENCES gmi.provider_search_observations
);
{_protect("provider_search_claims")}
"""


# Only the reviewer can attest an actual, correctly identified game. Its proof
# must be the exact committed result of the named predecessor, even for turn 1.
_PREVIOUS = """
    IF NOT EXISTS (
        SELECT FROM (
            SELECT * FROM gmi.lookup_orders
            UNION ALL SELECT * FROM gmi.provider_turn_orders
        ) o JOIN gmi.research_trial_discovery_runs d ON d.operation_id=o.request
        JOIN (SELECT * FROM gmi.lookup_cells
              UNION ALL SELECT * FROM gmi.provider_turn_cells) x USING(request)
        WHERE o.request=p_previous AND o.application=a.application
          AND o.origin=a.origin AND o.owner_id=a.owner_id AND x.envelope IS NULL
          AND d.closed AND NOT d.failed
          AND (SELECT count(*) FROM gmi.research_trial_discovery b
               WHERE b.operation_id=o.request AND b.provider='igdb'
                 AND b.completed AND b.response_observed)=4
          AND (SELECT count(DISTINCT stage) FROM (
                  SELECT request,stage,proof,recorded FROM gmi.lookup_facts
                  UNION ALL
                  SELECT request,stage,proof,recorded FROM gmi.provider_turn_facts
               ) f WHERE f.request=o.request AND f.recorded<=cut
                 AND (f.stage IN ('closed','revoked','destroyed')
                    OR (f.stage='observed' AND f.proof=p_result)))=4)
       OR EXISTS(SELECT FROM gmi.provider_turn_reviews WHERE previous=p_previous)
       OR (p_ordinal=2 AND NOT EXISTS (
         SELECT FROM gmi.provider_search_claims c
         JOIN gmi.provider_turn_reviews r USING(request,execution_permit)
         JOIN gmi.research_trial_discovery_runs d ON d.operation_id=c.parent
         JOIN gmi.provider_search_observations b USING(execution_permit,ordinal)
         WHERE c.execution_permit=p_scope AND c.ordinal=1 AND c.request=p_previous
           AND r.use_case='name' AND d.closed AND NOT d.failed
           AND d.owner_user_id=a.owner_id AND c.claimed+interval '10 minutes'<cut
           AND b.witness::jsonb->'sequence'=doc->'sequence'
           AND (SELECT count(*) FROM gmi.research_trial_discovery w
             WHERE w.operation_id=c.parent) BETWEEN 1 AND 3
           AND NOT EXISTS (SELECT FROM gmi.research_trial_discovery w
             WHERE w.operation_id=c.parent AND (NOT w.completed
               OR NOT w.response_observed OR w.provider<>'wikidata'))))
    THEN RAISE EXCEPTION 'Predecessor not confirmed'; END IF;
"""


def offer() -> str:
    return f"""
CREATE FUNCTION gmi.provider_search_offer(
    p_request uuid,p_scope text,p_ordinal integer,p_previous uuid,p_result text,
    p_observation text,p_witness text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $offer$
DECLARE a gmi.provider_scopes%ROWTYPE; doc jsonb; release jsonb;
        cut timestamptz; approved timestamptz; expires timestamptz;
BEGIN
{OPERATOR_GUARD}
{FENCE}
    SELECT * INTO STRICT a FROM gmi.provider_scopes s
      WHERE s.execution_permit=p_scope AND s.purpose='name' AND s.turns=2
        AND s.period_seconds=600 AND s.deadline<=s.starts+interval '30 minutes'
        AND (s.inserted_xid=pg_current_xact_id())=(p_ordinal=1)
        AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops x
                        WHERE x.execution_permit=p_scope);
    IF octet_length(p_witness)>98304 OR p_observation='{ZERO}' OR p_result='{ZERO}'
       OR p_observation IS DISTINCT FROM
          encode(sha256(convert_to(p_witness,'UTF8')),'hex')
    THEN RAISE EXCEPTION 'Invalid search observation'; END IF;
    doc:=p_witness::jsonb;
    release:=doc#>'{{evidence,manifest,clearance}}';
    cut:=(release#>>'{{observation,starts}}')::timestamptz;
    approved:=(release#>>'{{decision,approved}}')::timestamptz;
    expires:=(release#>>'{{decision,until}}')::timestamptz;
    IF (p_ordinal IN (1,2) AND (doc->>'ordinal')::integer=p_ordinal
        AND doc-ARRAY['window','sequence','ordinal','evidence']='{{}}'::jsonb
        AND (doc->'evidence')-ARRAY['manifest','review']='{{}}'::jsonb
        AND doc#>>'{{sequence,decision}}'=a.risk_decision
        AND jsonb_array_length(doc#>'{{sequence,names}}')=2
        AND release#>>'{{decision,permission}}'=p_scope
        AND (doc#>>'{{evidence,manifest,order,deadline}}')::timestamptz=expires
        AND release#>>'{{decision,purpose}}'='ordinary-name-search-v1'
        AND release#>>'{{decision,identity_proof}}'=(
            doc#>'{{sequence,names}}'->>(p_ordinal-1))
        AND release#>>'{{decision,generation}}'=a.isolation
        AND release#>>'{{case,security}}'=a.security_review
        AND release#>>'{{case,compatibility}}'=a.compatibility_review
        AND doc#>>'{{evidence,manifest,order,deployment}}'=a.deployment
        AND doc#>>'{{evidence,manifest,order,owner_id}}'=a.owner_id::text
        AND doc#>>'{{evidence,manifest,order,origin}}'=a.origin::text
        AND doc#>>'{{evidence,manifest,order,application}}'=a.application
        AND isfinite(cut) AND cut<=approved AND approved>=a.starts
        AND approved<=clock_timestamp() AND expires>clock_timestamp()
        AND expires<=a.deadline AND expires<=date_bin(interval '10 minutes',
            approved,a.starts)+interval '10 minutes') IS NOT TRUE
    THEN RAISE EXCEPTION 'Invalid search observation'; END IF;
{_PREVIOUS}
    INSERT INTO gmi.provider_search_observations(
        execution_permit,ordinal,previous,previous_proof,name_pin,observation,
        approved,expires,witness,actor,command_id)
    VALUES(p_scope,p_ordinal,p_previous,p_result,
        release#>>'{{decision,identity_proof}}',p_observation,approved,expires,
        p_witness,encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
        p_request);
    RETURN true;
END
$offer$;
REVOKE ALL ON FUNCTION gmi.{OFFER} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{OFFER} TO gmi_operator_runtime;
"""


_SESSION = (
    "\n        d.owner_user_id=p_owner AND d.trial_id=p_trial\n"
    "        AND NOT d.closed AND NOT d.failed\n"
    "        AND d.session_id="
    "nullif(current_setting('app.password_session_id',true),'')::uuid\n"
    "        AND d.credential_digest=decode(nullif(\n"
    "             current_setting('app.password_credential_digest',true),''),'hex')\n"
)


def claim() -> str:
    return f"""
CREATE FUNCTION gmi.provider_search_claim(
    p_owner uuid,p_trial uuid,p_build text,p_fence text,p_parent uuid,p_request uuid,
    p_name text,p_take boolean)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $claim$
DECLARE b gmi.provider_search_observations%ROWTYPE;
BEGIN
    IF p_take THEN
{FENCE}
    END IF;
    PERFORM gmi.password_policy_lock();
    IF p_owner IS DISTINCT FROM
       nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR p_take IS NULL
    THEN RAISE EXCEPTION 'Unavailable observation'; END IF;
    SELECT x.* INTO STRICT b FROM gmi.provider_search_observations x
      JOIN gmi.provider_scopes a USING(execution_permit)
      JOIN gmi.evaluation_source_calls e ON e.permit=a.origin
      JOIN gmi.evaluation_source_windows w USING(sample)
      JOIN gmi.research_trial_discovery_runs d ON d.operation_id=p_parent
      WHERE {_SESSION}
        AND a.owner_id=p_owner AND w.owner_id=p_owner AND w.trial_id=p_trial
        AND a.deployment=p_build AND a.isolation=p_fence AND a.purpose='name'
        AND x.name_pin=p_name AND x.inserted_xid<>pg_current_xact_id()
        AND x.approved<=d.admitted_at AND clock_timestamp()<x.expires
        AND NOT EXISTS (SELECT FROM gmi.provider_scope_stops s
                        WHERE s.execution_permit=x.execution_permit)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_source_results
                        WHERE permit=a.origin)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows
                        WHERE stopped_at IS NULL)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL);
    IF p_take THEN
        IF EXISTS(SELECT FROM gmi.research_trial_discovery WHERE operation_id=p_parent)
            OR EXISTS(SELECT FROM gmi.provider_turn_reviews WHERE previous=b.previous)
            OR EXISTS(SELECT FROM gmi.research_trial_discovery_runs
                      WHERE operation_id=p_request)
            OR EXISTS(SELECT FROM gmi.source_turns WHERE provider='igdb'
                      AND state IN ('waiting','running'))
            OR EXISTS(SELECT FROM gmi.research_trials other
                WHERE other.trial_id<>p_trial
                  AND gmi.source_provider_unknown(other.trial_id,'igdb',p_request))
        THEN RAISE EXCEPTION 'Observation not available'; END IF;
        INSERT INTO gmi.provider_search_claims(execution_permit,ordinal,parent,request)
            VALUES(b.execution_permit,b.ordinal,p_parent,p_request);
        RETURN b.witness;
    END IF;
    IF NOT EXISTS (SELECT FROM gmi.provider_search_claims c
        JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
        JOIN gmi.provider_turn_orders o USING(request)
        WHERE c.execution_permit=b.execution_permit AND c.ordinal=b.ordinal
        AND c.request=p_request AND c.parent=p_parent AND r.use_case='name'
        AND c.inserted_xid<>pg_current_xact_id()
        AND o.inserted_xid<>pg_current_xact_id()
        AND NOT EXISTS(SELECT FROM gmi.provider_turn_facts f WHERE f.request=p_request
                       AND f.stage IN ('withdrawn','unknown','uncertain','rejected',
                                       'cancelled','unavailable'))
        AND gmi.provider_turn_other_unknown(p_trial,'igdb',p_request) IS FALSE)
    THEN RAISE EXCEPTION 'Missing committed claim'; END IF;
    RETURN 'current';
END
$claim$;
REVOKE ALL ON FUNCTION gmi.{CLAIM} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CLAIM} TO gmi_authenticated_runtime;
"""


def withdrawal(sql: str) -> str:
    """Guard a current companion send without competing with the IGDB worker."""
    return replace_once(
        sql,
        FENCE,
        FENCE
        + """
    IF pg_try_advisory_xact_lock(18413,16) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Search handoff in progress'; END IF;
""",
    )


def fence(sql: str) -> str:
    """An ordinary draw must not bypass a scope's narrower serial grant."""
    marker = "    INSERT INTO gmi.provider_turn_orders"
    guard = f"""
    IF EXISTS (SELECT FROM gmi.provider_search_observations
               WHERE execution_permit=p_execution)
       AND NOT EXISTS (
         SELECT FROM gmi.provider_search_observations o
         JOIN gmi.provider_search_claims c USING(execution_permit,ordinal)
         JOIN gmi.research_trial_discovery_runs d ON d.operation_id=c.parent
         WHERE o.execution_permit=p_execution AND o.previous=p_previous
           AND o.name_pin=current_setting('app.search_name_pin',true)
           AND o.approved=p_approved AND o.expires=p_until
           AND c.request=p_request AND c.inserted_xid<>pg_current_xact_id()
           AND {_SESSION.replace("=p_trial", "=trial")})
    THEN RAISE EXCEPTION 'Unreviewed name draw'; END IF;
"""
    return replace_once(sql, marker, guard + marker)
