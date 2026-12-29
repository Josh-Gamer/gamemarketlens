"""SC175. No grant writer, dispatcher, credential, material or payment path.

A future permit would bind a closed predecessor, both directions of the
preview and a fresh association. Its absence disables all three functions.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

RECORD = "review_prepare(uuid,uuid,text,integer,integer,text,text,text)"
WITNESS = "review_witness(uuid,uuid,integer,integer,text,text,text)"
READ = "review_receipt(uuid,uuid,integer,integer,text)"


def storage() -> str:
    return """
CREATE TABLE gmi.review_preparation (
    generation integer PRIMARY KEY CHECK(generation=12),
    preview integer NOT NULL CHECK(preview=8),
    predecessor integer NOT NULL CHECK(predecessor=11)
        REFERENCES gmi.evaluation_panel_r2(singleton),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    request uuid NOT NULL UNIQUE
        CHECK(request<>'00000000-0000-0000-0000-000000000000'::uuid),
    release text NOT NULL CHECK(release ~ '^[a-f0-9]{40}$'),
    predecessor_seal text NOT NULL CHECK(predecessor_seal ~ '^[a-f0-9]{64}$'),
    scope text NOT NULL CHECK(scope ~ '^[a-f0-9]{64}$'),
    preview_pin text NOT NULL CHECK(preview_pin ~ '^[a-f0-9]{64}$'),
    association text NOT NULL CHECK(association ~ '^[a-f0-9]{64}$'),
    witness_actor text NOT NULL CHECK(witness_actor ~ '^[a-f0-9]{64}$'),
    reader_actor text NOT NULL
        CHECK(reader_actor ~ '^[a-f0-9]{64}$' AND reader_actor<>witness_actor),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at)),
    CHECK(scope<>preview_pin AND scope<>association AND preview_pin<>association)
);
ALTER TABLE gmi.review_preparation ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.review_preparation FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.review_preparation FROM PUBLIC;
GRANT SELECT ON gmi.review_preparation TO gmi_auth_function_owner;
CREATE POLICY review_preparation_read ON gmi.review_preparation
    FOR SELECT TO gmi_auth_function_owner USING(true);

CREATE TABLE gmi.review_receipts (
    position integer PRIMARY KEY CHECK(position BETWEEN 0 AND 12),
    request uuid NOT NULL REFERENCES gmi.review_preparation(request),
    prior text NOT NULL UNIQUE CHECK(prior ~ '^[a-f0-9]{64}$'),
    proof text NOT NULL UNIQUE CHECK(proof ~ '^[a-f0-9]{64}$' AND proof<>prior),
    recorded timestamptz NOT NULL CHECK(isfinite(recorded))
);
ALTER TABLE gmi.review_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.review_receipts FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.review_receipts FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.review_receipts TO gmi_auth_function_owner;
CREATE POLICY review_receipts_read ON gmi.review_receipts
    FOR SELECT TO gmi_auth_function_owner USING(true);
CREATE POLICY review_receipts_append ON gmi.review_receipts
    FOR INSERT TO gmi_auth_function_owner WITH CHECK(true);
"""


_GUARD = """
    IF p_request IS NULL OR p_owner IS NULL OR p_generation IS DISTINCT FROM 12
       OR p_position IS NULL OR p_position NOT BETWEEN 0 AND 12
       OR p_scope IS NULL OR p_scope !~ '^[a-f0-9]{64}$'
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Unbound review' USING ERRCODE='B7501'; END IF;
    IF NOT EXISTS (SELECT FROM gmi.review_preparation WHERE generation=12)
    THEN RAISE EXCEPTION 'Inactive review' USING ERRCODE='B7502'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT a.* INTO grant_row FROM gmi.review_preparation a
    JOIN gmi.evaluation_panel_r2 g ON g.singleton=a.predecessor
        AND g.owner_id=a.owner_id AND g.seal=a.predecessor_seal
    JOIN gmi.evaluation_plans p ON p.study=g.study AND p.seal=g.seal
        AND p.owner_id=g.owner_id AND p.withdrawn IS NOT NULL
    WHERE a.generation=p_generation AND a.request=p_request AND a.scope=p_scope
        AND a.owner_id=p_owner AND a.preview=8 AND a.until_at>clock_timestamp()
        AND a.request<>g.ticket;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Inactive review' USING ERRCODE='B7502';
    END IF;
"""

_SERVICE = """
    IF p_owner IS DISTINCT FROM
           nullif(current_setting('app.current_user_id',true),'')::uuid
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR p_release IS DISTINCT FROM grant_row.release
       OR p_position NOT IN (0,1)
       OR p_proof IS DISTINCT FROM (CASE WHEN p_position=0
            THEN grant_row.preview_pin ELSE grant_row.association END)
    THEN RAISE EXCEPTION 'Review refused' USING ERRCODE='B7503'; END IF;
"""

_OBSERVER = """
    IF grant_row.witness_actor IS DISTINCT FROM
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
    THEN RAISE EXCEPTION 'Observer refused' USING ERRCODE='B7504'; END IF;
"""

_APPEND = """
    IF p_prior IS NULL OR p_proof IS NULL OR p_proof !~ '^[a-f0-9]{64}$'
       OR p_proof IN (repeat('0',64),p_scope,grant_row.predecessor_seal)
       OR (p_position=0 AND p_prior<>p_scope)
       OR (p_position>0 AND NOT EXISTS(
            SELECT FROM gmi.review_receipts r
            WHERE r.request=p_request AND r.position=p_position-1
              AND r.proof=p_prior AND r.recorded<=clock_timestamp()
              AND r.xmin<>pg_current_xact_id()::xid))
       OR EXISTS(SELECT FROM gmi.review_receipts WHERE position>=p_position)
    THEN RAISE EXCEPTION 'Review order refused' USING ERRCODE='B7505'; END IF;
    stamp:=clock_timestamp();
    IF stamp>=grant_row.until_at THEN
        RAISE EXCEPTION 'Review expired' USING ERRCODE='B7506';
    END IF;
    INSERT INTO gmi.review_receipts(position,request,prior,proof,recorded)
        VALUES(p_position,p_request,p_prior,p_proof,stamp);
    RETURN true;
"""

_READ = """
    SELECT r.proof INTO result FROM gmi.review_receipts r
        WHERE r.request=p_request AND r.position=p_position
          AND r.recorded<=clock_timestamp()
          AND r.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid;
    IF result IS NULL OR clock_timestamp()>=grant_row.until_at THEN
        RAISE EXCEPTION 'Receipt unavailable' USING ERRCODE='B7507';
    END IF;
    RETURN result;
"""


def _function(signature: str, *, service: bool, read: bool = False) -> str:
    role = "gmi_authenticated_runtime" if service else "gmi_operator_runtime"
    release = "p_release text," if service else ""
    fields = "" if read else ",p_prior text,p_proof text"
    kind = "text" if read else "boolean"
    check = _SERVICE if service else _OBSERVER
    if read:
        check = _OBSERVER.replace("grant_row.witness_actor", "grant_row.reader_actor")
    if not service and not read:
        check += """
    IF p_position<2 THEN
        RAISE EXCEPTION 'Not a witness' USING ERRCODE='B7508';
    END IF;
"""
    return f"""
CREATE FUNCTION gmi.{signature.split("(")[0]}(
    p_request uuid,p_owner uuid,{release}p_generation integer,
    p_position integer,p_scope text{fields})
RETURNS {kind} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $review$
DECLARE
    grant_row gmi.review_preparation%ROWTYPE;
    stamp timestamptz;
    result text;
BEGIN
{"" if service else OPERATOR_GUARD}
{_GUARD}
{check}
{_READ if read else _APPEND}
END
$review$;
REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role};
"""


def functions() -> str:
    return "\n".join(
        (
            _function(RECORD, service=True),
            _function(WITNESS, service=False),
            _function(READ, service=False, read=True),
        )
    )
