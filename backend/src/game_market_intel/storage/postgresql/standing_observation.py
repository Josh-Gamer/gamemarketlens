"""Operator-only, append-only observations for SC132 standing applications.

Observe the same reconciled predecessor at a later cut only if the old
observation expired unused. Claims, including ambiguous acknowledgements, are
permanent charges. Budget units reserve *all* companions including cleanup.
"""

from game_market_intel.storage.postgresql import product_observation, provider_gap
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

OFFER = "provider_observe(uuid,text,integer,uuid,text,text,text,text,text,text,text)"
# Lane, purpose, standard draws, recovery draws, HTTP and admitted bytes per draw.
UNITS = (
    ("name", "name", 5, 1, 7, 2376704),
    ("identity", "identity", 3, 1, 10, 2900992),
    ("profile", "profile", 2, 1, 4, 541696),
    ("prepared", "image", 2, 0, 5, 3687424),
    ("web", "image", 1, 0, 7, 8930304),
    ("pdf", "image", 1, 0, 7, 8930304),
)


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_observations (
    command_id uuid NOT NULL UNIQUE,
    execution_permit text NOT NULL REFERENCES gmi.provider_intervals,
    ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 17),
    previous uuid NOT NULL,
    previous_proof text NOT NULL CHECK(previous_proof ~ '{PIN}'),
    purpose text NOT NULL,
    observation text PRIMARY KEY CHECK(observation ~ '{PIN}'),
    replaces text UNIQUE REFERENCES gmi.provider_observations,
    approved timestamptz NOT NULL CHECK(isfinite(approved)),
    expires timestamptz NOT NULL CHECK(isfinite(expires) AND expires>approved
        AND expires<=approved+interval '10 minutes'),
    witness text NOT NULL CHECK(octet_length(witness) BETWEEN 1 AND 98304),
    lane text NOT NULL,
    intent text NOT NULL CHECK(intent ~ '{PIN}' AND intent<>'{ZERO}'),
    recovery text CHECK(recovery ~ '{PIN}' AND recovery<>'{ZERO}'),
    http integer NOT NULL CHECK(http>0),
    bytes_reserved bigint NOT NULL CHECK(bytes_reserved>0),
    actor text NOT NULL,
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE(execution_permit,ordinal,observation)
);
CREATE UNIQUE INDEX provider_first_offer ON gmi.provider_observations
    (execution_permit,ordinal) WHERE replaces IS NULL;
{_protect("provider_observations")}
"""


def pair() -> str:
    """Check the two original rows in place without exposing either to callers."""
    # Only a companion checking its own live send can encounter the IGDB
    # debit before settlement. Match the journal head, request and exact permit.
    # A closed, unobserved debit or any other operation still blocks the pair.
    source = replace_once(
        provider_gap._DISCOVERY,
        "FROM gmi.research_trial_discovery\n    WHERE provider='igdb'",
        """FROM gmi.research_trial_discovery debit
    WHERE provider='igdb' AND NOT EXISTS (
        SELECT FROM gmi.provider_turn_facts f
        JOIN gmi.provider_turn_reviews link USING(request)
        WHERE link.execution_permit=p_scope AND link.use_case='name'
          AND f.request=p_active AND f.request=debit.operation_id
          AND f.permit=debit.permit_id AND NOT debit.completed
          AND f.stage IN ('issuing','validating','querying','revoking')
          AND NOT EXISTS(SELECT FROM gmi.provider_turn_facts n
                         WHERE n.request=f.request AND n.ordinal>f.ordinal))""",
    )
    for key, expr in (
        (":owner", "s.owner_id"),
        (":trial", "v.trial_id"),
        (":app", "s.application"),
        (":origin", "s.origin"),
    ):
        source = replace_once(source, key, expr)
    return f"""
CREATE FUNCTION gmi.provider_pair(p_scope text,p_gap jsonb,p_active uuid DEFAULT NULL)
RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $pair$
    SELECT EXISTS(
        SELECT FROM gmi.provider_intervals i JOIN gmi.provider_scopes s
          USING(execution_permit)
        JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
        JOIN gmi.evaluation_source_windows v USING(sample)
        CROSS JOIN LATERAL ({source}) g
        WHERE i.execution_permit=p_scope AND i.gap=g.accounting
          AND p_gap->>'parent'=g.parent AND p_gap->>'permit'=g.permit
          AND p_gap->>'accounting'=g.accounting
          AND (p_gap->>'dispatched')::timestamptz=g.dispatched_at
          AND (p_gap->>'recovery_recorded')::timestamptz=g.recorded_at
          AND p_gap->>'issuance'='unknown' AND p_gap->>'cleanup'='unconfirmed'
          AND p_gap->>'attribution'='possibly-shared'
          AND p_gap->>'parent_state'='failed-closed'
          AND p_gap->>'trial'=encode(sha256(convert_to(
                to_json(v.trial_id)::text,'UTF8')),'hex'))
$pair$;
REVOKE ALL ON FUNCTION gmi.provider_pair(text,jsonb,uuid) FROM PUBLIC;
"""


# A closed original search may have dispatched zero Wikidata calls. The
# standing permission is a ceiling. Never force a call to complete the set.
SEARCH_SETTLED = """
    EXISTS(SELECT FROM gmi.research_trial_discovery_runs parent_run
           WHERE parent_run.operation_id=c.parent AND parent_run.closed
             AND parent_run.owner_user_id=s.owner_id AND parent_run.trial_id=w.trial_id
             AND (SELECT count(*) FROM gmi.research_trial_discovery b
                  WHERE b.operation_id=c.parent)<=3
             AND NOT EXISTS(SELECT FROM gmi.research_trial_discovery b
                   WHERE b.operation_id=c.parent
                     AND (b.provider<>'wikidata' OR NOT b.completed
                          OR NOT b.response_observed)))
"""


def _reserve() -> str:
    units = ",\n".join(str(row) for row in UNITS)
    return f"""
    SELECT * INTO STRICT grant_row FROM gmi.provider_intervals
        WHERE execution_permit=p_scope;
    risk:=release->'joint';
    IF (risk->>'version'='provider-joint-risk-v1'
        AND risk->>'study'=grant_row.study
        AND risk->>'decision'=grant_row.decision
        AND risk->>'application'=a.application
        AND risk->'withdrawn'='false'::jsonb
        AND (risk->>'verified')::timestamptz<=cut
        AND (risk->>'expires')::timestamptz>=expires
        AND gmi.provider_pair(p_scope,risk->'discovery')
        AND cut>=a.starts
        AND doc->'window'->>'authorization'=grant_row.decision
        AND doc->>'lane'=p_lane AND doc->>'intent'=p_intent
        AND (doc->>'recovery') IS NOT DISTINCT FROM p_recovery
        AND grant_row.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
        AND NOT EXISTS (SELECT FROM gmi.provider_decision_stops
                        WHERE decision=grant_row.decision)) IS NOT TRUE
    THEN RAISE EXCEPTION 'Unverified risk or scope'; END IF;
    SELECT * INTO STRICT unit FROM (VALUES {units})
        cap(lane,purpose,normal,repair,http,amount)
        WHERE lane=p_lane AND purpose=doc->>'purpose';
    IF EXISTS (
        SELECT FROM gmi.provider_draws c
        JOIN gmi.provider_scopes s USING(execution_permit)
        JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
        JOIN gmi.evaluation_source_windows w USING(sample)
        WHERE c.request=p_previous AND c.purpose='name'
          AND NOT ({SEARCH_SETTLED}))
    THEN RAISE EXCEPTION 'Search accounting incomplete'; END IF;
    IF p_replaces IS NOT NULL AND NOT EXISTS (
        SELECT FROM gmi.provider_observations z
        WHERE z.observation=p_replaces AND z.execution_permit=p_scope
          AND z.ordinal=p_ordinal AND z.expires<=cut AND z.previous=p_previous
          AND z.previous_proof=p_result AND z.lane=p_lane AND z.intent=p_intent
          AND z.recovery IS NOT DISTINCT FROM p_recovery
          AND z.inserted_xid<>pg_current_xact_id()
          AND NOT EXISTS (SELECT FROM gmi.provider_observations n
                          WHERE n.replaces=p_replaces))
    THEN RAISE EXCEPTION 'Replacement unavailable'; END IF;
    IF EXISTS (
       SELECT FROM gmi.provider_draws c
       JOIN gmi.provider_observations t USING(execution_permit,ordinal,observation)
       JOIN gmi.provider_intervals i USING(execution_permit)
       WHERE (c.execution_permit=p_scope AND c.ordinal=p_ordinal)
          OR (i.decision=grant_row.decision AND
              (c.request NOT IN (SELECT request FROM gmi.provider_turn_reviews)
               OR (t.lane=p_lane AND t.intent=p_intent)
               OR t.recovery=p_recovery)))
       OR (SELECT count(*) FROM gmi.provider_draws c
           JOIN gmi.provider_observations t USING(execution_permit,ordinal,observation)
           JOIN gmi.provider_intervals i USING(execution_permit)
           WHERE i.decision=grant_row.decision AND t.lane=p_lane
             AND (t.recovery IS NULL)=(p_recovery IS NULL))
          >=unit.normal
       -- No covered prior failure has an independently reconciled successor yet.
       OR p_recovery IS NOT NULL
    THEN RAISE EXCEPTION 'Prior claim or exhausted lane'; END IF;
    INSERT INTO gmi.provider_observations(
        execution_permit,ordinal,previous,previous_proof,purpose,observation,
        approved,expires,witness,actor,command_id,replaces,lane,intent,recovery,
        http,bytes_reserved)
    VALUES(p_scope,p_ordinal,p_previous,p_result,unit.purpose,p_observation,
        approved,expires,p_witness,grant_row.actor,p_request,p_replaces,p_lane,
        p_intent,p_recovery,unit.http,unit.amount);
"""


def offer() -> str:
    """Use SC131's operator, predecessor, scope, lease and ticket checks."""
    template = product_observation.offer().replace(product_observation.OFFER, OFFER)
    start = template.index("    INSERT INTO gmi.provider_product_observations")
    end = template.index("    RETURN true;", start)
    sql = template[:start] + _reserve() + template[end:]
    sql = replace_once(sql, "gmi.provider_product_offer(", "gmi.provider_observe(")
    sql = replace_once(
        sql,
        "p_witness text)",
        """p_witness text,p_replaces text,
    p_lane text,p_intent text,p_recovery text)""",
    )
    sql = replace_once(
        sql,
        "DECLARE a ",
        """DECLARE grant_row gmi.provider_intervals%ROWTYPE;
        unit record; risk jsonb;
        a """,
    )
    sql = replace_once(
        sql,
        "AND NOT ('name'=ANY(string_to_array(substr(s.purpose,9),',')))",
        "AND s.inserted_xid<>pg_current_xact_id()",
    )
    sql = replace_once(
        sql, "'previous','result',", "'previous','result','intent','lane','recovery',"
    )
    return sql
