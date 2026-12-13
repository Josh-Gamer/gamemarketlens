"""Isolated extension of the SC125 permit and fee mechanisms.

Never an Alembic input or part of the runtime catalog. The verification
bootstrap checks the exact disposable cluster before installation. The
trusted fixture owns admission. Neither runtime principal can insert a plan.
"""

# ruff: noqa: E501
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql.quality_study_commands import CLAIM_SQL
from game_market_intel.storage.postgresql.quality_study_schema import CONSUME_HOLD


def _fragment(start, end):
    if CLAIM_SQL.count(start) != 1 or CLAIM_SQL.count(end) != 1:
        raise ValueError("Study SQL boundary has changed.")
    return CLAIM_SQL[
        CLAIM_SQL.index(start) : CLAIM_SQL.index(end, CLAIM_SQL.index(start))
    ]


RESERVE = _fragment(
    "    IF gmi.research_cost_availability",
    "    UPDATE gmi.quality_study_cases SET reserved_at",
)
CONFIRM = _fragment(
    "        IF d IS DISTINCT FROM r.account_day",
    "        UPDATE gmi.quality_study_cases SET invoked_at",
)

TABLES = f"""
ALTER TABLE gmi.model_queue DROP CONSTRAINT model_queue_kind_check;
ALTER TABLE gmi.model_queue ADD CONSTRAINT model_queue_kind_check
    CHECK(kind IN('research','translation','strategy','news','experiment'));
CREATE TABLE gmi.lab_runs (
    id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id),
    spec jsonb NOT NULL, admission jsonb NOT NULL, plan jsonb NOT NULL,
    binding text NOT NULL UNIQUE, publication jsonb NOT NULL, deadline timestamptz NOT NULL CHECK(isfinite(deadline)),
    material bytea NOT NULL CHECK(octet_length(material) BETWEEN 1 AND 4194304
        AND encode(sha256(material),'hex')=publication->>'material_sha256'),
    release_key uuid, release_until timestamptz,
    replies jsonb NOT NULL DEFAULT '[]' CHECK(jsonb_array_length(replies)<=16),
    sealed bytea CHECK(octet_length(sealed) BETWEEN 1 AND 4194304),
    head text NOT NULL, history jsonb NOT NULL DEFAULT '[]', pending jsonb,
    worker uuid, fence integer NOT NULL DEFAULT 0, until_at timestamptz, permit uuid,
    confirmation uuid, account_day date, reserved bigint NOT NULL DEFAULT 0,
    observation jsonb, closure jsonb, closed timestamptz, revoked timestamptz,
    CHECK (admission->>'plan_sha256'='{PLAN}' AND admission->>'pricing_sha256'='{POSTREVIEW_POLICY}'
        AND (admission->>'policy_revision')::int=39 AND (admission->>'budget')::bigint={MAXIMUM}
        AND id=(admission->>'grant_id')::uuid AND owner_id=(admission->>'owner')::uuid
        AND deadline=(admission->>'deadline')::timestamptz),
    CHECK (jsonb_array_length(plan)=16 AND jsonb_array_length(history)<=16 AND reserved BETWEEN 0 AND {MAXIMUM}),
    CHECK ((closed IS NULL)=(closure IS NULL))
);
CREATE UNIQUE INDEX lab_sample ON gmi.lab_runs((spec->>'study'),(spec->>'sample'));
CREATE TABLE gmi.lab_events (
    id uuid NOT NULL REFERENCES gmi.lab_runs(id), seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(), action text NOT NULL,
    actor text NOT NULL DEFAULT encode(sha256(convert_to(session_user,'UTF8')),'hex'),
    fence integer NOT NULL, head text NOT NULL, event jsonb
);
CREATE UNIQUE INDEX lab_once ON gmi.lab_events(id,action,((event->>'edition'))) WHERE action='pdf';
ALTER TABLE gmi.lab_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.lab_runs FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.lab_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.lab_events FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.lab_runs,gmi.lab_events FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.lab_runs,gmi.lab_events TO gmi_auth_function_owner;
GRANT UPDATE(head,history,pending,worker,fence,until_at,permit,confirmation,account_day,reserved,
    observation,closure,closed,revoked,release_key,release_until,plan,replies,sealed,publication)
    ON gmi.lab_runs TO gmi_auth_function_owner;
CREATE POLICY lab_internal ON gmi.lab_runs TO gmi_auth_function_owner USING(true) WITH CHECK(true);
CREATE POLICY lab_append ON gmi.lab_events TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

# Only the bounded, server-produced ASCII receipt and skip tuples are hashed.
# All scalar strings there are identifiers, ISO times, hashes or fixed enums.
HASH = """
CREATE FUNCTION gmi.lab_compact(v jsonb) RETURNS text
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog,gmi,pg_temp AS $f$
BEGIN
    IF jsonb_typeof(v)='object' THEN
        RETURN (SELECT '{'||string_agg(to_json(k)::text||':'||gmi.lab_compact(j),',' ORDER BY k COLLATE "C")||'}'
                FROM jsonb_each(v) AS t(k,j));
    ELSIF jsonb_typeof(v)='array' THEN
        RETURN (SELECT '['||string_agg(gmi.lab_compact(j),',' ORDER BY n)||']'
                FROM jsonb_array_elements(v) WITH ORDINALITY AS t(j,n));
    END IF;
    RETURN v::text;
END;$f$;
CREATE FUNCTION gmi.lab_digest(v jsonb) RETURNS text LANGUAGE sql IMMUTABLE STRICT
SET search_path=pg_catalog,gmi,pg_temp AS $f$
    SELECT encode(sha256(convert_to(gmi.lab_compact(v),'UTF8')),'hex')
$f$;
"""

# The queue ticket stays ready for the bounded study window. Native recovery
# can expire a permit but cannot refund or reconcile this study's dispatches.
# No experiment is submitted as a product job or an existing paid operation.
GUARD = (
    """
CREATE FUNCTION gmi.lab_command(p_owner uuid,p_id uuid,a text,b jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $f$
DECLARE
    r gmi.lab_runs%ROWTYPE; ticket gmi.model_queue%ROWTYPE; stamp timestamptz; d date;
    operator_only boolean:=a IN ('confirm','observe','revoke','expire','fail','restore','prepare','seal');
    streaming boolean;
    sid uuid; cred bytea; policy text; ver text; limits jsonb; due bigint; amount bigint;
    n integer; item jsonb; op jsonb; pin text; entry jsonb; output text; verdict text;
    event_data jsonb; status text; receipt jsonb; finish boolean:=false; snapshot jsonb;
BEGIN
    IF a IS NULL OR a NOT IN ('read','enter','take','reserve','confirm','dispatch','observe',
        'settle','skip','cancel','revoke','publish','expire','fail','authorize','pdf','access','restore','prepare','seal')
        OR p_id IS NULL OR p_owner IS NULL OR b IS NULL OR jsonb_typeof(b)<>'object'
        OR octet_length(b::text)>(CASE a WHEN 'seal' THEN 8388608 WHEN 'observe' THEN 1048576 ELSE 4096 END)
    THEN RAISE EXCEPTION 'Invalid command'; END IF;
    IF operator_only THEN
        IF NOT pg_has_role(session_user,'gmi_operator_runtime','member') THEN
            RAISE EXCEPTION 'Operator required' USING ERRCODE='42501'; END IF;
        PERFORM gmi.password_policy_lock();
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    ELSE
        IF NOT pg_has_role(session_user,'gmi_authenticated_runtime','member')
           OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Active owner required' USING ERRCODE='42501'; END IF;
        sid:=nullif(current_setting('app.password_session_id',true),'')::uuid;
        cred:=decode(nullif(current_setting('app.password_credential_digest',true),''),'hex');
        policy:=nullif(current_setting('app.password_policy_version',true),'');
        IF sid IS NULL OR cred IS NULL OR policy IS NULL THEN RAISE EXCEPTION 'No session'; END IF;
    END IF;
    SELECT * INTO STRICT r FROM gmi.lab_runs WHERE id=p_id AND owner_id=p_owner FOR UPDATE;
    streaming:=r.spec->>'executor'='restricted-execution-v1';
    IF (a IN ('prepare','seal') AND streaming IS DISTINCT FROM true)
        OR (a='observe' AND streaming IS DISTINCT FROM true AND octet_length(b::text)>4096)
    THEN RAISE EXCEPTION 'Not an execution'; END IF;
    SELECT * INTO ticket FROM gmi.model_queue WHERE kind='experiment' AND operation_id=p_id AND owner_user_id=p_owner FOR UPDATE;
    stamp:=clock_timestamp(); d:=stamp::date;
    IF stamp<(r.admission->>'opened')::timestamptz OR (NOT operator_only AND ticket.operation_id IS NOT NULL AND
        (ticket.session_id<>sid OR ticket.credential_digest<>cred OR ticket.session_policy<>policy))
    THEN RAISE EXCEPTION 'Unavailable grant'; END IF;
    IF a='read' THEN
        IF b<>'{}' THEN RAISE EXCEPTION 'Invalid read'; END IF;
    ELSIF a='restore' THEN
        IF r.revoked IS NOT NULL OR stamp>=r.deadline OR ticket.operation_id IS NULL
           OR (r.closed IS NULL AND (ticket.state<>'ready' OR r.permit IS NULL OR stamp>=r.until_at
                OR b<>jsonb_build_object('permit',r.permit,'fence',r.fence)))
           OR (r.closed IS NOT NULL AND (ticket.state<>'finished' OR r.release_key IS NULL OR stamp>=r.release_until
                OR b<>jsonb_build_object('access',r.release_key)))
        THEN RAISE EXCEPTION 'No custody permit'; END IF;
        UPDATE gmi.lab_runs SET release_key=NULL,release_until=NULL WHERE id=r.id;
        INSERT INTO gmi.lab_events(id,action,fence,head) VALUES(r.id,a,r.fence,r.head);
        IF streaming AND r.closed IS NULL THEN
            RETURN jsonb_build_object('material',convert_from(r.material,'UTF8'),
                'sha256',r.publication->>'material_sha256','replies',r.replies);
        END IF;
        IF streaming THEN
            RETURN jsonb_build_object('material',convert_from(r.sealed,'UTF8'),'sha256',r.publication->>'sealed_sha256');
        END IF;
        RETURN jsonb_build_object('sha256',r.publication->>'material_sha256','material',convert_from(r.material,'UTF8'));
    ELSIF a IN ('authorize','pdf','access') THEN
        IF r.closed IS NULL OR r.revoked IS NOT NULL OR r.closure->>'status' NOT IN ('completed','partial')
            OR stamp>=r.deadline OR ticket.state IS DISTINCT FROM 'finished'
            OR (a IN ('authorize','access') AND b<>jsonb_build_object('head',r.head))
            OR (a='pdf' AND ((r.publication->'pdf' ? (b->>'edition')) IS DISTINCT FROM true
                OR b<>jsonb_build_object('edition',b->>'edition')))
        THEN RAISE EXCEPTION 'No reading permit'; END IF;
        INSERT INTO gmi.lab_events(id,action,fence,head,event) VALUES(r.id,a,r.fence,r.head,b);
        IF a='access' THEN
            r.release_key:=gen_random_uuid();
            UPDATE gmi.lab_runs SET release_key=r.release_key,release_until=least(stamp+interval '5 seconds',r.deadline)
                WHERE id=r.id;
            RETURN to_jsonb(r.release_key);
        END IF;
        RETURN to_jsonb(r.deadline);
    ELSIF a='revoke' AND r.closed IS NOT NULL AND r.revoked IS NULL AND b='{}' THEN
        r.revoked:=stamp;
    ELSIF r.revoked IS NOT NULL OR r.closed IS NOT NULL THEN
        RAISE EXCEPTION 'Grant closed';
    ELSIF a IN ('cancel','revoke','fail','expire') THEN
        IF b<>'{}' OR ((stamp>=r.deadline)<>(a='expire')) THEN RAISE EXCEPTION 'Invalid closure'; END IF;
        status:=CASE a WHEN 'expire' THEN 'expired' WHEN 'fail' THEN 'failed' ELSE 'cancelled' END;
        IF a='revoke' THEN r.revoked:=stamp; END IF;
        IF r.pending->>'state'='reserved' THEN
            due:=(r.pending->>'held')::bigint; amount:=0;
"""
    + CONSUME_HOLD
    + """
            r.pending:=r.pending||'{"held":0,"state":"released"}'::jsonb;
        ELSIF r.pending IS NOT NULL THEN status:='unresolved';
        END IF;
        finish:=true;
    ELSE
        IF stamp>=r.deadline OR NOT EXISTS(SELECT 1 FROM gmi.product_queue_control
            WHERE singleton=1 AND accepting AND claiming)
            OR EXISTS(SELECT 1 FROM gmi.product_jobs WHERE closed_at IS NULL)
            OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
            OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN ('ready','running','recovering')
                AND (kind<>'experiment' OR operation_id<>r.id))
            OR EXISTS(SELECT 1 FROM gmi.paired_report_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            OR EXISTS(SELECT 1 FROM gmi.quality_study_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            OR EXISTS(SELECT 1 FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
        THEN RAISE EXCEPTION 'Inactive study'; END IF;
        IF a='enter' THEN
            IF ticket.operation_id IS NOT NULL OR b<>jsonb_build_object('binding',r.binding)
                OR (SELECT count(*) FROM gmi.model_queue WHERE state='waiting')>=12
                OR gmi.model_risk_availability(p_owner,0) IS DISTINCT FROM 'available'
                OR gmi.research_cost_availability(p_owner) IS DISTINCT FROM 'available'
            THEN RAISE EXCEPTION 'No ticket'; END IF;
            INSERT INTO gmi.model_queue(kind,operation_id,owner_user_id,session_id,credential_digest,session_policy,state,deadline)
                VALUES('experiment',r.id,p_owner,sid,cred,policy,'waiting',r.deadline);
        ELSIF ticket.operation_id IS NULL OR ticket.deadline<>r.deadline OR ticket.state NOT IN ('waiting','ready') THEN
            RAISE EXCEPTION 'Missing queue authority';
        ELSIF a='take' THEN
            IF b<>jsonb_build_object('binding',r.binding) OR stamp<r.until_at OR r.fence>=64
                OR r.pending->>'state'='unknown'
                OR (ticket.state='waiting' AND r.id IS DISTINCT FROM (SELECT operation_id FROM gmi.model_queue
                    WHERE state='waiting' ORDER BY created_at,operation_id LIMIT 1))
            THEN RAISE EXCEPTION 'No claim'; END IF;
            UPDATE gmi.model_queue SET state='ready' WHERE kind='experiment' AND operation_id=r.id;
            r.worker:=gen_random_uuid(); r.fence:=r.fence+1; r.permit:=gen_random_uuid();
            r.until_at:=least(stamp+interval '2 seconds',r.deadline);
        ELSE
            IF ticket.state<>'ready' OR r.permit IS NULL OR stamp>=r.until_at
                OR b->>'permit' IS DISTINCT FROM r.permit::text OR b->'fence' IS DISTINCT FROM to_jsonb(r.fence)
            THEN RAISE EXCEPTION 'Expired worker'; END IF;
"""
)
