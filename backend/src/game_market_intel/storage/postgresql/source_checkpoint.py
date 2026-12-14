"""Append-only, ticket-bound acquisition projections. No provider credentials."""

from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    _route,
)
from game_market_intel.storage.postgresql.evaluation_schedule import groups
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.evaluation_supply import COMMON

ACCESS = f"evaluation_projection({COMMON},integer,text,boolean,bytea)"
_ARGS = _LEASE + ",p_first integer,p_key text"
_CALL = f"gmi.evaluation_projection({_COMMON},p_first,p_key,"
ROUTES = (
    _Route("source_read", _ARGS, "bytea", _CALL + "false,NULL)"),
    _Route(
        "source_save",
        _ARGS + ",p_data bytea",
        "bytea",
        _CALL + "true,p_data)",
    ),
)


def gateway() -> str:
    return "".join(_route(route) for route in ROUTES)


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_projections (
    sample uuid NOT NULL,
    slot integer NOT NULL,
    binding text NOT NULL,
    ticket uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    prior text NOT NULL CHECK(prior ~ '^[a-f0-9]{{64}}$'),
    worker uuid NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    recorded timestamptz NOT NULL CHECK(isfinite(recorded)),
    checksum bytea NOT NULL CHECK(octet_length(checksum)=32),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 4194304
        AND checksum=sha256(content)),
    PRIMARY KEY(sample,slot),
    FOREIGN KEY(sample,slot,binding)
        REFERENCES gmi.evaluation_source_plan(sample,slot,binding)
);
{_protect("evaluation_projections")}

CREATE FUNCTION gmi.evaluation_projection(
    who uuid,task uuid,bound text,agent uuid,gen bigint,token uuid,expected text,
    first_pos integer,proof text,writing boolean,payload bytea
) RETURNS bytea LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $projection$
DECLARE
    subject uuid; last_pos integer; stamp timestamptz; result bytea;
    started timestamptz; document jsonb;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,gen,token,expected);
    SELECT g.last_slot INTO STRICT last_pos FROM (VALUES
{groups()}
    ) AS g(first_slot,last_slot,supplier,seconds) WHERE g.first_slot=first_pos;
    SELECT w.sample INTO STRICT subject FROM gmi.evaluation_source_windows w
        JOIN gmi.evaluation_tickets t USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE t.ticket=task AND w.owner_id=who AND w.sample=r.samples[t.lane]
          AND w.approval=r.approval AND w.trial_id=r.trial_id
          AND w.stopped_at IS NULL AND w.deadline>clock_timestamp()
          AND w.activated_at IS NOT NULL AND t.stopped IS NULL;
    SELECT min(issued) INTO STRICT started FROM gmi.evaluation_source_calls
        WHERE sample=subject AND (slot>16)=(first_pos>16);
    stamp:=clock_timestamp();
    IF writing IS NULL OR writing<>(payload IS NOT NULL)
       OR proof IS NULL OR started IS NULL OR stamp>=started+interval '120 seconds'
       OR (first_pos<=16) IS DISTINCT FROM (expected=bound)
       OR (SELECT count(*) FROM gmi.evaluation_source_calls c
           JOIN gmi.evaluation_source_results x USING(permit)
           WHERE c.sample=subject AND c.slot BETWEEN first_pos AND last_pos
             AND c.binding=proof AND x.complete AND x.status=200
             AND x.cost_nano=0 AND x.observed BETWEEN c.issued AND stamp)
          <>last_pos-first_pos+1
    THEN RAISE EXCEPTION 'No completed source group'; END IF;
    IF writing THEN
        IF octet_length(payload) NOT BETWEEN 1 AND 4194304
           OR EXISTS(SELECT FROM gmi.evaluation_source_plan p
                WHERE p.sample=subject AND p.slot NOT BETWEEN first_pos AND last_pos
                  AND NOT EXISTS (SELECT FROM gmi.evaluation_projections d
                    JOIN (VALUES {groups()}) g(a,b,s,n) ON g.a=d.slot
                    WHERE d.sample=p.sample AND p.slot BETWEEN g.a AND g.b))
        THEN RAISE EXCEPTION 'Incomplete prefix'; END IF;
        document:=convert_from(payload,'UTF8')::jsonb;
        IF jsonb_typeof(document) IS DISTINCT FROM 'object'
           OR document->>'version' IS DISTINCT FROM 'paired-source-step-v1'
           OR document->>'slot' IS DISTINCT FROM first_pos::text
           OR document->>'binding' IS DISTINCT FROM proof
           OR document->>'sample' IS DISTINCT FROM subject::text
           OR document->>'ticket' IS DISTINCT FROM task::text
           OR document->>'prior' IS DISTINCT FROM expected
           OR jsonb_typeof(document->'data') IS DISTINCT FROM 'object'
           OR document - ARRAY['version','slot','binding','sample','ticket',
                'prior','context','receipts','captured','data'] <> '{{}}'::jsonb
        THEN RAISE EXCEPTION 'Invalid source projection'; END IF;
        INSERT INTO gmi.evaluation_projections
            VALUES(subject,first_pos,proof,task,expected,agent,gen,stamp,
                   sha256(payload),payload);
        RETURN sha256(payload);
    END IF;
    SELECT d.content INTO STRICT result FROM gmi.evaluation_projections d
        WHERE d.ticket=task AND d.sample=subject AND d.slot=first_pos
          AND d.prior=expected AND d.binding=proof AND d.checksum=sha256(d.content)
          AND d.recorded BETWEEN started AND stamp;
    RETURN result;
END
$projection$;
REVOKE ALL ON FUNCTION gmi.{ACCESS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ACCESS} TO gmi_auth_function_owner;
"""
