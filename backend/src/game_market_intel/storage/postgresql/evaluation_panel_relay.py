"""SC172. One blind failure, one encrypted reference, no retry or error body."""

from game_market_intel.storage.postgresql import evaluation_panel_start as start
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _Route,
    authenticated,
)

ROUTE = _Route(
    "panel_failure",
    "p_task uuid,p_bound text,p_op uuid,p_contact uuid,p_attempt text,"
    "p_key text,p_opaque bytea",
    "boolean",
    "",
)
TAKE = "take_panel_failure(uuid,uuid,uuid,text,bytea,boolean)"

# The migration installs the two pins with preview seven. Neither a web session
# nor the operator role alone has the local reader's one-use capability. A
# terminal row cannot be refilled. Only the restricted function sees the blob.
STORAGE = """
CREATE TABLE gmi.evaluation_panel_relay (
    singleton integer PRIMARY KEY CHECK(singleton=7)
        REFERENCES gmi.evaluation_panel_preview(singleton),
    fingerprint text NOT NULL CHECK(fingerprint ~ '^[a-f0-9]{64}$'
        AND fingerprint<>repeat('0',64)),
    reader text NOT NULL CHECK(reader ~ '^[a-f0-9]{64}$'
        AND reader<>repeat('0',64) AND reader<>fingerprint),
    ticket uuid UNIQUE REFERENCES gmi.evaluation_panel_starts(ticket),
    operation uuid UNIQUE REFERENCES gmi.evaluation_holds(operation),
    contact uuid UNIQUE REFERENCES gmi.evaluation_contacts(contact),
    attempt text CHECK(attempt ~ '^[a-f0-9]{32}$'),
    queued timestamptz,
    cutoff timestamptz,
    opaque bytea CHECK(octet_length(opaque)=384),
    cleared timestamptz CHECK(isfinite(cleared)),
    CHECK(num_nonnulls(ticket,operation,contact,attempt,queued,cutoff) IN (0,6)
        AND (queued IS NULL OR (isfinite(queued) AND queued<cutoff
            AND cutoff<=queued+interval '24 hours'))
        AND ((opaque IS NOT NULL)=(queued IS NOT NULL AND cleared IS NULL))
        AND (cleared IS NULL OR queued IS NULL OR cleared>=queued))
);
ALTER TABLE gmi.evaluation_panel_relay ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_panel_relay FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_panel_relay FROM PUBLIC;
GRANT SELECT, UPDATE(ticket,operation,contact,attempt,queued,cutoff,opaque,cleared)
    ON gmi.evaluation_panel_relay TO gmi_auth_function_owner;
CREATE POLICY evaluation_relay_insert ON gmi.evaluation_panel_relay
    FOR INSERT TO gmi_schema_owner WITH CHECK (ticket IS NULL AND cleared IS NULL);
CREATE POLICY evaluation_relay_internal ON gmi.evaluation_panel_relay
    TO gmi_auth_function_owner USING (true) WITH CHECK (true);
"""

INSERT = """INSERT INTO gmi.evaluation_panel_relay(singleton,fingerprint,reader)
VALUES (7,:fingerprint,:reader)"""

_SEND_SCOPE = f"""
    {start._TARGET}
      AND g.singleton=11 AND g.ticket=p_task AND t.binding=p_bound
      AND {start._ACTIVE} AND {start._INTACT}
      AND clock_timestamp()<least(l.until_at,a.auth_until)
      AND EXISTS (
          SELECT FROM gmi.evaluation_positions v
          JOIN gmi.evaluation_holds h USING(operation)
          JOIN gmi.evaluation_contacts c USING(operation)
          WHERE v.ticket=p_task AND v.operation=p_op AND v.position BETWEEN 4 AND 36
            AND v.slot BETWEEN 24 AND 41 AND v.request IS NOT NULL
            AND c.ordinal=0 AND c.contact=p_contact
            AND c.worker=l.worker AND c.generation=l.fence
            AND c.received IS NULL AND c.checked<=clock_timestamp()
            AND h.dispatched IS NOT NULL AND h.response_id IS NULL
            AND NOT EXISTS (SELECT FROM gmi.evaluation_results WHERE operation=p_op))
"""

_SEND = f"""
{authenticated(ROUTE)}
    IF p_attempt IS NULL OR p_attempt !~ '^[a-f0-9]{{32}}$'
       OR octet_length(p_opaque) IS DISTINCT FROM 384
    THEN RAISE EXCEPTION 'Invalid failure association'; END IF;
    SELECT least(a.auth_until,g.deadline,t.deadline,s.absolute_expires_at,
            s.idle_expires_at,clock_timestamp()+interval '24 hours'),l.until_at
        INTO STRICT boundary,write_until
{_SEND_SCOPE}
    FOR SHARE OF t,p,s,l;
    PERFORM 1 FROM gmi.evaluation_panel_relay
        WHERE singleton=7 AND fingerprint=p_key AND cleared IS NULL AND queued IS NULL
        FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable failure channel'; END IF;
    -- The relay lock can outlive the policy in the first snapshot.
    -- Recheck in a new statement without moving either cutoff.
    PERFORM 1 {_SEND_SCOPE};
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable failure channel'; END IF;
    UPDATE gmi.evaluation_panel_relay
    SET ticket=p_task,operation=p_op,contact=p_contact,
        attempt=p_attempt,queued=clock_timestamp(),cutoff=boundary,opaque=p_opaque
        WHERE singleton=7 AND fingerprint=p_key AND cleared IS NULL AND queued IS NULL
          AND clock_timestamp()<least(boundary,write_until);
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable failure channel'; END IF;
    RETURN true;"""

SEND = start._function(
    ROUTE.signature,
    "," + ROUTE.fields,
    "boolean",
    "DECLARE boundary timestamptz; write_until timestamptz;",
    _SEND,
)

# The independent local reader checks the matching operation before transfer.
# Hash the one-use reader proof once for the separate erasure custodian.
# Neither its digest in storage nor the erasure token grants a read.
_READ_SCOPE = f"""
        FROM gmi.evaluation_panel_r2 g
        JOIN gmi.evaluation_panel_starts a ON a.ticket=g.ticket
        JOIN gmi.evaluation_plans p ON p.study=g.study
        JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket
        JOIN gmi.model_queue q ON q.operation_id=g.ticket AND q.kind='experiment'
        JOIN gmi.application_sessions s ON s.session_id=q.session_id
        WHERE g.singleton=11 AND g.ticket=p_ticket AND g.owner_id=p.owner_id
          AND g.owner_id=s.user_id AND s.revoked_at IS NULL
          AND s.session_token_hash=q.credential_digest
          AND a.session_pin={start._SESSION}
          AND p.withdrawn IS NULL AND t.stopped IS NULL
          AND gmi.designated_test_account(g.owner_id) IS TRUE
          AND gmi.private_research_member(g.owner_id,p.trial_id) IS TRUE
          AND gmi.evaluation_policy_active() IS TRUE
          AND clock_timestamp()<least(r.cutoff,s.absolute_expires_at,s.idle_expires_at)
          AND NOT EXISTS (
              SELECT FROM gmi.evaluation_results WHERE operation=p_operation)
"""

CONSUME = f"""
CREATE FUNCTION gmi.take_panel_failure(
    p_ticket uuid,p_operation uuid,p_contact uuid,p_key text,p_proof bytea,
    p_destroy boolean
) RETURNS TABLE(attempt text,opaque bytea,cutoff timestamptz)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $take$
DECLARE r gmi.evaluation_panel_relay%ROWTYPE; boundary timestamptz;
BEGIN
{start._FRESH}
    SELECT * INTO STRICT r FROM gmi.evaluation_panel_relay b
        WHERE b.singleton=7 AND b.cleared IS NULL AND b.ticket=p_ticket
          AND b.operation=p_operation AND b.contact=p_contact AND b.fingerprint=p_key
          AND p_destroy IS NOT NULL AND octet_length(p_proof)=32
          AND b.reader=encode(sha256(CASE WHEN p_destroy IS TRUE THEN p_proof
                                      ELSE sha256(p_proof) END),'hex')
        FOR UPDATE;
    UPDATE gmi.evaluation_panel_relay b
       SET opaque=NULL,cleared=clock_timestamp() WHERE b.singleton=7;
    IF p_destroy IS FALSE AND clock_timestamp()<r.cutoff THEN
        SELECT least(r.cutoff,a.auth_until,g.deadline,p.deadline,t.deadline,
                     s.absolute_expires_at,s.idle_expires_at)
            INTO boundary {_READ_SCOPE}
        FOR SHARE OF p,t,s;
        IF NOT FOUND OR clock_timestamp()>=boundary THEN RETURN; END IF;
        -- The ticket locks do not fence changes to the member or policy.
        -- A new statement sees revocations committed during the lock wait.
        PERFORM 1 {_READ_SCOPE};
        IF FOUND AND clock_timestamp()<boundary THEN
            RETURN QUERY SELECT r.attempt,r.opaque,r.cutoff;
        END IF;
    END IF;
END
$take$;
REVOKE ALL ON FUNCTION gmi.{TAKE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{TAKE} TO gmi_operator_runtime;
"""
