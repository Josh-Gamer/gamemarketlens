"""Internal lease and original-document journal for registered studies.

All data stays in restricted custody. Public roles cannot mint permits or
append a document. Callers verify release, ownership, source rights and
lineage independently. A content digest is not an authorization.
"""

from game_market_intel.storage.postgresql import (
    evaluation_attestation,
    evaluation_publication,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

CLAIM = "evaluation_claim(uuid,uuid,text,uuid)"
FENCE = "evaluation_fence(uuid,uuid,text,uuid,bigint,uuid,text)"
PUT = "evaluation_put(uuid,text,text,integer,text,bytea)"
TIP = "evaluation_tip(uuid)"


def definitions() -> str:
    return f"""
CREATE TABLE gmi.evaluation_leases (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_tickets(ticket),
    worker uuid NOT NULL, fence bigint NOT NULL CHECK(fence>0),
    token_hash bytea NOT NULL CHECK(octet_length(token_hash)=32),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at))
);
{_protect("evaluation_leases", "worker, fence, token_hash, until_at")}
CREATE TABLE gmi.evaluation_entries (
    ticket uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    seq integer NOT NULL CHECK(seq BETWEEN 1 AND 3458),
    kind text NOT NULL CHECK(kind IN ('collection','strategy','inventory','inputs',
        'pair','panel','review','request','skip','dispatch','response')),
    position integer NOT NULL CHECK(position BETWEEN 0 AND 1152),
    prior text NOT NULL CHECK(prior ~ '^[a-f0-9]{{64}}$'),
    evidence text NOT NULL CHECK(evidence ~ '^[a-f0-9]{{64}}$'),
    checksum text NOT NULL CHECK(checksum ~ '^[a-f0-9]{{64}}$'),
    head text NOT NULL UNIQUE CHECK(head ~ '^[a-f0-9]{{64}}$'),
    recorded timestamptz NOT NULL CHECK(isfinite(recorded)),
    worker uuid,
    generation bigint,
    CHECK((kind='response' AND worker IS NULL AND generation IS NULL)
        OR (kind<>'response' AND worker IS NOT NULL AND generation IS NOT NULL
            AND generation>0)),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 16777216
        AND checksum=encode(sha256(content),'hex')),
    PRIMARY KEY(ticket,seq), UNIQUE(ticket,kind,position), UNIQUE(ticket,prior)
);
{_protect("evaluation_entries")}
{evaluation_attestation.storage()}
{evaluation_publication.storage()}

CREATE FUNCTION gmi.evaluation_tip(task uuid)
RETURNS text LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog
AS $tip$
    SELECT coalesce((SELECT head FROM gmi.evaluation_entries
        WHERE ticket=task ORDER BY seq DESC LIMIT 1),binding)
        FROM gmi.evaluation_tickets WHERE ticket=task
$tip$;
REVOKE ALL ON FUNCTION gmi.{TIP} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{TIP} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_claim(who uuid,task uuid,bound text,agent uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $claim$
DECLARE
    t gmi.evaluation_tickets%ROWTYPE;
    l gmi.evaluation_leases%ROWTYPE;
    token uuid; expiry timestamptz; stamp timestamptz;
BEGIN
    IF agent IS NULL OR agent='00000000-0000-0000-0000-000000000000'::uuid
       OR current_setting('transaction_isolation')<>'read committed'
       OR gmi.lock_daily_product_execution(who) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Not claimable'; END IF;
    SELECT * INTO STRICT t FROM gmi.evaluation_tickets
        WHERE ticket=task AND binding=bound FOR UPDATE;
    SELECT * INTO l FROM gmi.evaluation_leases WHERE ticket=task FOR UPDATE;
    stamp:=clock_timestamp();
    IF l.until_at>stamp OR l.worker=agent
       OR EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=task AND worker=agent)
       OR gmi.evaluation_active(who,task,bound) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Not claimable'; END IF;
    token:=gen_random_uuid();
    expiry:=least(t.deadline,stamp+interval '60 seconds');
    INSERT INTO gmi.evaluation_leases AS current_lease
        VALUES(task,agent,coalesce(l.fence,0)+1,sha256(uuid_send(token)),expiry)
        ON CONFLICT(ticket) DO UPDATE SET worker=excluded.worker,
            fence=excluded.fence,token_hash=excluded.token_hash,
            until_at=excluded.until_at;
    RETURN jsonb_build_object('permit',token,'fence',coalesce(l.fence,0)+1,
        'until',expiry,'head',gmi.evaluation_tip(task));
END
$claim$;
REVOKE ALL ON FUNCTION gmi.{CLAIM} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CLAIM} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_fence(
    who uuid,task uuid,bound text,agent uuid,seq_no bigint,token uuid,expected text
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $check$
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR gmi.lock_daily_product_execution(who) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Worker unavailable'; END IF;
    PERFORM 1 FROM gmi.evaluation_tickets
        WHERE ticket=task AND binding=bound FOR UPDATE;
    IF NOT FOUND OR gmi.evaluation_active(who,task,bound) IS DISTINCT FROM true
       OR gmi.evaluation_tip(task) IS DISTINCT FROM expected OR expected IS NULL
       OR NOT EXISTS (SELECT FROM gmi.evaluation_leases
           WHERE ticket=task AND worker=agent AND fence=seq_no
              AND token_hash=sha256(uuid_send(token))
              AND until_at>clock_timestamp() FOR UPDATE)
    THEN RAISE EXCEPTION 'Stale custody or worker'; END IF;
    RETURN true;
END
$check$;
REVOKE ALL ON FUNCTION gmi.{FENCE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{FENCE} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_put(
    task uuid,expected text,tag text,pos integer,proof text,payload bytea
) RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $put$
DECLARE
    idx integer; checksum text; next_head text;
    agent uuid; gen bigint; recorded_at timestamptz;
BEGIN
    PERFORM 1 FROM gmi.evaluation_tickets WHERE ticket=task FOR UPDATE;
    IF NOT FOUND OR expected IS NULL
       OR gmi.evaluation_tip(task) IS DISTINCT FROM expected
       OR payload IS NULL OR octet_length(payload) NOT BETWEEN 1 AND 16777216
       OR (tag IN ('request','response','skip') AND octet_length(payload)>4194304)
    THEN RAISE EXCEPTION 'Stale or invalid custody'; END IF;
    SELECT coalesce(max(seq),0)+1 INTO idx FROM gmi.evaluation_entries
        WHERE ticket=task;
    recorded_at:=clock_timestamp();
    -- A reply may arrive after withdrawal or a lease change. Never
    -- attribute it to the worker currently claiming the ticket.
    IF tag<>'response' THEN
        SELECT worker,fence INTO STRICT agent,gen FROM gmi.evaluation_leases
            WHERE ticket=task AND until_at>recorded_at;
    END IF;
    checksum:=encode(sha256(payload),'hex');
    next_head:=encode(sha256(convert_to('paired-entry-v1/'||task||'/'||idx||'/'||
        expected||'/'||tag||'/'||pos||'/'||proof||'/'||checksum||'/'||
        coalesce(agent::text,'-')||'/'||coalesce(gen::text,'-'),'UTF8')),'hex');
    INSERT INTO gmi.evaluation_entries VALUES(task,idx,tag,pos,expected,proof,
        checksum,next_head,recorded_at,agent,gen,payload);
    RETURN next_head;
END
$put$;
REVOKE ALL ON FUNCTION gmi.{PUT} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{PUT} TO gmi_auth_function_owner;
"""
