"""Short encrypted cell for the exact admitted session, never a token cache."""

from game_market_intel.storage.postgresql.lookup_gateway import FENCE

CUSTODY = (
    "lookup_custody(uuid,text,text,integer,text,text,bytea,text,"
    "timestamptz,timestamptz,bytea)"
)
CELL = "lookup_cell(uuid,text,text,text,bytea)"


def custody() -> str:
    return f"""
CREATE FUNCTION gmi.lookup_custody(p_request uuid,p_assignment text,p_clearance text,
    p_expected integer,p_stage text,p_scope text,p_cap bytea,p_proof text,
    p_stamp timestamptz,p_end timestamptz,p_envelope bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $custody$
DECLARE
    a gmi.lookup_orders%ROWTYPE; prior_cell gmi.lookup_facts%ROWTYPE;
    current_auth text; n integer; latest timestamptz; moment timestamptz;
    expires_at timestamptz; issued timestamptz; receiving boolean; p_worker text;
BEGIN
{FENCE}
    a:=gmi.lookup_bound(p_request,p_assignment,p_clearance);
    SELECT count(*),max(stamp),min(expires),min(stamp) FILTER(WHERE stage='issuing')
       INTO n,latest,expires_at,issued FROM gmi.lookup_facts WHERE request=p_request;
    SELECT * INTO prior_cell FROM gmi.lookup_facts WHERE request=p_request
        AND worker IS NOT NULL ORDER BY ordinal DESC LIMIT 1;
    SELECT stage INTO current_auth FROM gmi.lookup_facts WHERE request=p_request
        AND worker IS NULL AND stage<>'withdrawn' ORDER BY ordinal DESC LIMIT 1;
    moment:=clock_timestamp();
    p_worker:=encode(sha256(p_cap),'hex');
    receiving:=p_stage IN ('receiving','sealed','unavailable');
    IF octet_length(p_cap) IS DISTINCT FROM 32
       OR issued IS NULL OR p_expected IS DISTINCT FROM n
       OR p_stamp<latest OR p_stamp>moment OR p_end IS NULL
       OR (p_envelope IS NOT NULL) IS DISTINCT FROM (p_stage='sealed')
       OR NOT EXISTS(SELECT FROM (VALUES
           ('initial','receiving'),('receiving','sealed'),('receiving','unavailable'),
           ('unavailable','claim'),('sealed','claim'),('sealed','recovering'),
           ('recovering','claim'),('claim','revoked'),('claim','uncertain'),
           ('receiving','destroyed'),('sealed','destroyed'),('recovering','destroyed'),
           ('unavailable','destroyed'),('claim','destroyed'),('revoked','destroyed'),
           ('uncertain','destroyed')
       ) e(previous,successor)
       WHERE previous=coalesce(prior_cell.stage,'initial') AND successor=p_stage)
    THEN RAISE EXCEPTION 'Invalid custody successor'; END IF;
    IF p_stage='receiving' THEN
        IF current_auth IS DISTINCT FROM 'granted'
           OR p_end>least(issued+interval '5 minutes',a.deadline,expires_at)
           OR NOT EXISTS(SELECT FROM gmi.source_turns t
                WHERE t.operation_id=p_request AND t.provider='igdb'
                  AND t.state='running' AND p_end<=t.lease_until
                  AND p_end<=t.parent_deadline
                  AND p_end<=gmi.source_parent_deadline(a.owner_id,p_request,'search'))
           OR p_end<=moment OR p_end<=p_stamp
        THEN RAISE EXCEPTION 'No bound receipt'; END IF;
    ELSIF prior_cell.bound IS DISTINCT FROM p_scope OR NOT EXISTS (
        SELECT FROM gmi.lookup_facts WHERE request=p_request AND stage='receiving'
            AND expires=p_end AND bound=p_scope)
    THEN RAISE EXCEPTION 'Changed custody'; END IF;
    IF (receiving AND p_worker IS DISTINCT FROM a.executor)
       OR (p_stage='recovering' AND p_worker IS DISTINCT FROM a.custodian)
       OR (p_stage IN ('claim','revoked','uncertain')
           AND p_worker IS DISTINCT FROM prior_cell.worker)
       OR (p_stage='destroyed' AND p_worker NOT IN (a.custodian,a.executor))
       OR (p_stage IN ('sealed','recovering','claim')
           AND moment>=least(p_end,expires_at))
       OR (p_stage='sealed' AND current_auth IS DISTINCT FROM 'granted')
       OR (p_stage IN ('recovering','claim')
           AND current_auth NOT IN ('cleanup','observed'))
       OR (p_stage='revoked' AND current_auth IS DISTINCT FROM 'revoking')
       OR (p_stage='destroyed' AND moment<p_end AND prior_cell.stage<>'revoked')
    THEN RAISE EXCEPTION 'No custody permission'; END IF;
    IF p_stage='sealed' THEN
        INSERT INTO gmi.lookup_cells(request,envelope) VALUES(p_request,p_envelope);
    ELSIF p_stage='destroyed' THEN
        UPDATE gmi.lookup_cells SET envelope=NULL WHERE request=p_request;
    END IF;
    INSERT INTO gmi.lookup_facts(request,ordinal,stage,proof,bound,stamp,recorded,
        expires,worker)
    VALUES(p_request,n+1,p_stage,p_proof,p_scope,p_stamp,clock_timestamp(),
        CASE WHEN p_stage='receiving' THEN p_end END,p_worker);
    RETURN true;
END
$custody$;
REVOKE ALL ON FUNCTION gmi.{CUSTODY} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CUSTODY} TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.lookup_cell(p_request uuid,p_assignment text,p_clearance text,
    p_scope text,p_cap bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $cell$
DECLARE a gmi.lookup_orders%ROWTYPE; value_bytes bytea;
BEGIN
    {FENCE}
    a:=gmi.lookup_bound(p_request,p_assignment,p_clearance);
    SELECT c.envelope
        INTO STRICT value_bytes
    FROM gmi.lookup_cells c JOIN gmi.lookup_facts f USING(request)
    WHERE c.request=p_request AND f.stage='receiving' AND f.bound=p_scope
      AND octet_length(p_cap)=32
      AND EXISTS (
        SELECT FROM gmi.lookup_facts latest
        WHERE latest.request=p_request AND latest.bound=p_scope
          AND latest.ordinal=(SELECT max(ordinal) FROM gmi.lookup_facts
              WHERE request=p_request AND worker IS NOT NULL)
          AND latest.worker=encode(sha256(p_cap),'hex')
          AND ((latest.stage='sealed' AND latest.worker=a.executor)
            OR (latest.stage='recovering' AND latest.worker=a.custodian)))
      AND clock_timestamp() < least(a.deadline,f.expires,
          (SELECT min(expires) FROM gmi.lookup_facts WHERE request=p_request))
      AND c.envelope IS NOT NULL;
    RETURN value_bytes;
END
$cell$;
REVOKE ALL ON FUNCTION gmi.{CELL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CELL} TO gmi_authenticated_runtime;
"""
