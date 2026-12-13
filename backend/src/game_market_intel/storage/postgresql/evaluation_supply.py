"""Source stages in the existing fair queue, with one atomic shared charge.

An issued permit is not replayable. In particular, a missing observation
is a barrier even across study boundaries. IGDB cleanup and attachment of a
late observation need the original session, not a new execution grant.
"""

from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _TICKET,
    _Route,
    _route,
)
from game_market_intel.storage.postgresql.evaluation_schedule import groups
from game_market_intel.storage.postgresql.evaluation_source_journal import _values

COMMON = "uuid,uuid,text,uuid,bigint,uuid,text"
RENEW = f"evaluation_renew({COMMON},uuid)"
TURN = f"evaluation_turn({COMMON},uuid,integer,text,text,integer)"
ISSUE = f"evaluation_issue_source({COMMON},uuid,integer,text,uuid)"
CLOSE = "evaluation_source_result(uuid,uuid,text,uuid,integer,integer,boolean)"
ROUTES = (
    _Route(
        "renew",
        _LEASE + ",p_next uuid",
        "jsonb",
        f"gmi.evaluation_renew({_COMMON},p_next)",
    ),
    _Route(
        "source_trace",
        _TICKET,
        "jsonb",
        """(SELECT coalesce(jsonb_agg(jsonb_build_object(
                  'slot',x.slot,'scope',x.binding,'permit',x.permit,
                  'issued',x.issued,'observed',z.observed,'status',z.status,
                  'received',z.received,'complete',coalesce(z.complete,false),
                  'cost_nano',z.cost_nano) ORDER BY x.slot),'[]'::jsonb)
              FROM gmi.evaluation_source_calls x
              JOIN gmi.evaluation_source_windows w USING(sample)
              JOIN gmi.evaluation_tickets t USING(study)
              JOIN gmi.evaluation_rosters r USING(study)
              LEFT JOIN gmi.evaluation_source_results z USING(permit)
              WHERE t.ticket=p_task AND t.binding=p_bound AND w.study=p_study
                 AND w.owner_id=p_owner AND w.sample=r.samples[t.lane])""",
        True,
    ),
    _Route(
        "turn",
        _LEASE + ",p_turn uuid,p_start integer,p_key text,p_action text,p_ms integer",
        "jsonb",
        f"gmi.evaluation_turn({_COMMON},p_turn,p_start,p_key,p_action,p_ms)",
        True,
    ),
    _Route(
        "supply",
        _LEASE + ",p_turn uuid,p_slot integer,p_key text,p_permit uuid",
        "timestamptz",
        f"gmi.evaluation_issue_source({_COMMON},p_turn,p_slot,p_key,p_permit)",
        True,
    ),
    _Route(
        "source_result",
        _TICKET + ",p_permit uuid,p_status integer,p_bytes integer,p_ok boolean",
        "timestamptz",
        "gmi.evaluation_source_result(p_owner,p_task,p_bound,p_permit,p_status,p_bytes,p_ok)",
        True,
    ),
)


def gateway() -> str:
    return "".join(_route(route) for route in ROUTES)


def _turn() -> str:
    return f"""
-- Rotate a live lease between commands. Do not extend a source turn,
-- contact, ticket, approval window, operation or pending response deadline.
CREATE FUNCTION gmi.evaluation_renew(
    who uuid,task uuid,bound text,agent uuid,gen bigint,token uuid,expected text,
    successor uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $renew$
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,gen,token,expected);
    IF EXISTS(SELECT FROM gmi.source_turns WHERE operation_id=task
            AND purpose='experiment' AND state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Finish the current turn'; END IF;
    UPDATE gmi.evaluation_leases SET until_at=clock_timestamp()
        WHERE ticket=task AND until_at>clock_timestamp();
    IF NOT FOUND THEN RAISE EXCEPTION 'Expired worker'; END IF;
    -- The common claim guard requires a new journal identity.
    RETURN gmi.evaluation_claim(who,task,bound,successor);
END
$renew$;
REVOKE ALL ON FUNCTION gmi.{RENEW} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{RENEW} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_turn(
    who uuid,task uuid,bound text,agent uuid,gen bigint,token uuid,expected text,
    req uuid,first_pos integer,proof text,action text,remaining integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $turn$
DECLARE
    group_row record; parent timestamptz; subject uuid; result jsonb;
    count_prior integer;
BEGIN
    IF action IS NULL OR action NOT IN ('enter','claim','finish','cancel')
       OR req IS NULL OR req='00000000-0000-0000-0000-000000000000'::uuid
       OR proof IS NULL OR proof !~ '^[0-9a-f]{{64}}$' OR who IS NULL
       OR who IS DISTINCT FROM
            nullif(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Invalid study turn'; END IF;
    SELECT * INTO STRICT group_row FROM (VALUES
{groups()}
        ) AS g(first_slot,last_slot,supplier,seconds) WHERE first_slot=first_pos;
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=who FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable study owner'; END IF;
    IF action IN ('enter','claim') THEN
        PERFORM gmi.evaluation_fence(who,task,bound,agent,gen,token,expected);
        parent:=gmi.source_parent_deadline(who,task,'experiment');
        SELECT w.sample INTO STRICT subject FROM gmi.evaluation_source_windows w
          JOIN gmi.evaluation_tickets t USING(study)
          JOIN gmi.evaluation_rosters r USING(study)
          WHERE t.ticket=task AND w.owner_id=who AND w.sample=r.samples[t.lane]
            AND w.stopped_at IS NULL AND w.deadline>clock_timestamp();
        SELECT count(*) INTO count_prior FROM gmi.evaluation_positions v
          JOIN gmi.evaluation_results x USING(operation)
          WHERE v.ticket=task AND x.state='answered';
        IF parent IS NULL OR parent<=clock_timestamp()
           OR remaining IS NULL OR remaining NOT BETWEEN 1 AND 120000
           OR (first_pos=1 AND proof<>bound)
           OR NOT EXISTS (
                SELECT FROM gmi.evaluation_source_calls c
                JOIN gmi.evaluation_source_results z USING(permit)
                WHERE c.sample=subject AND z.complete AND z.status=200
                HAVING count(*)=ANY(CASE first_pos
                    WHEN 14 THEN ARRAY[4] WHEN 5 THEN ARRAY[7]
                    WHEN 9 THEN ARRAY[11] WHEN 10 THEN ARRAY[12]
                    WHEN 41 THEN ARRAY[20,24,28,32,36,40]
                    ELSE ARRAY[first_pos-1] END))
           OR count_prior<>(CASE WHEN first_pos>16 THEN 2 ELSE 0 END)
           OR (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)
              <>count_prior
           OR EXISTS(SELECT FROM gmi.evaluation_entries WHERE ticket=task
                AND kind=CASE WHEN first_pos>16 THEN 'strategy' ELSE 'collection' END)
           OR (action='claim' AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan
                WHERE sample=subject AND slot=first_pos AND binding=proof))
           OR (first_pos BETWEEN 5 AND 10 AND EXISTS (
                SELECT FROM gmi.evaluation_source_plan WHERE sample=subject
                 AND slot BETWEEN 5 AND 13 AND binding<>proof))
        THEN RAISE EXCEPTION 'Not the next source phase'; END IF;
    END IF;
    result:=gmi.source_turn_scoped_internal(who,req,task,group_row.supplier,
        'experiment','study-'||first_pos,action,remaining,parent);
    IF action='enter' AND result->>'outcome' IN ('running','waiting') THEN
        INSERT INTO gmi.evaluation_source_plan(sample,slot,binding)
            SELECT subject,i,proof
            FROM generate_series(first_pos,group_row.last_slot) i;
    END IF;
    RETURN result;
END
$turn$;
REVOKE ALL ON FUNCTION gmi.{TURN} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{TURN} TO gmi_auth_function_owner;
"""


def definitions() -> str:
    return (
        _turn()
        + f"""
CREATE FUNCTION gmi.evaluation_issue_source(
    who uuid,task uuid,bound text,agent uuid,gen bigint,token uuid,expected text,
    req uuid,pos integer,proof text,permit_id uuid
) RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $issue$
DECLARE
    w gmi.evaluation_source_windows%ROWTYPE;
    piece record; cleanup boolean; stamp timestamptz;
    allowance gmi.research_trial_sources%ROWTYPE;
BEGIN
    IF req IS NULL OR req IS DISTINCT FROM
         nullif(current_setting('app.source_turn_id',true),'')::uuid
       OR who IS NULL OR who IS DISTINCT FROM
         nullif(current_setting('app.current_user_id',true),'')::uuid
       OR permit_id IS NULL OR proof IS NULL OR expected IS NULL
    THEN RAISE EXCEPTION 'Missing source context'; END IF;
    SELECT * INTO STRICT piece FROM (VALUES
{_values()}
        ) v(idx,provider,grp,phase,cap) JOIN (VALUES
{groups()}
        ) g(first_pos,last_pos,supplier,seconds) ON idx BETWEEN first_pos AND last_pos
            AND provider=supplier WHERE idx=pos;
    cleanup:=piece.phase='revoke';
    IF NOT cleanup THEN
        PERFORM gmi.evaluation_fence(who,task,bound,agent,gen,token,expected);
    END IF;
    SELECT sw.* INTO STRICT w FROM gmi.evaluation_source_windows sw
        JOIN gmi.evaluation_tickets t USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE t.ticket=task AND t.binding=bound AND sw.sample=r.samples[t.lane]
            AND sw.owner_id=who AND r.trial_id=sw.trial_id;
    -- Take exactly the existing trial row, never a second per-study allowance.
    SELECT * INTO STRICT allowance FROM gmi.research_trial_sources
        WHERE trial_id=w.trial_id AND provider=piece.provider FOR UPDATE;
    -- The shared unknown-work fence blocks other IGDB consumers until
    -- this token cycle closes. Refuse to start without cleanup headroom.
    IF piece.phase='token' AND EXISTS (
        SELECT FROM (VALUES
{_values()}
        ) v(idx,provider,grp,phase,cap)
        WHERE idx BETWEEN pos AND piece.last_pos
        HAVING allowance.requests_occupied+count(*)>allowance.request_limit
            OR allowance.bytes_occupied+sum(cap)>allowance.byte_limit)
       OR allowance.requests_occupied>=allowance.request_limit
       OR allowance.bytes_occupied+piece.cap>allowance.byte_limit
    THEN RAISE EXCEPTION 'Insufficient shared source quota'; END IF;
    PERFORM gmi.source_dispatch_guard(who,task,piece.provider,'experiment',
        'study-'||piece.first_pos,cleanup);
    IF gmi.fence_evaluation_source(who,w.study,w.sample,w.approval,pos,
        piece.provider,piece.grp,piece.phase,piece.cap,proof,permit_id)
            IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unconfirmed issue'; END IF;
    UPDATE gmi.research_trial_sources SET requests_occupied=requests_occupied+1,
        bytes_occupied=bytes_occupied+piece.cap
        WHERE trial_id=w.trial_id AND provider=piece.provider;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing occupation'; END IF;
    SELECT issued INTO STRICT stamp FROM gmi.evaluation_source_calls
        WHERE permit=permit_id AND sample=w.sample AND slot=pos;
    RETURN stamp;
END
$issue$;
REVOKE ALL ON FUNCTION gmi.{ISSUE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ISSUE} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_source_result(
    who uuid,task uuid,bound text,permit_id uuid,status_code integer,
    size_bytes integer,finished boolean
) RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $result$
DECLARE
    subject uuid; stamp timestamptz;
BEGIN
    SELECT w.sample INTO STRICT subject FROM gmi.evaluation_source_windows w
        JOIN gmi.evaluation_tickets t USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_source_calls x USING(sample)
        WHERE t.ticket=task AND t.binding=bound AND w.sample=r.samples[t.lane]
          AND w.owner_id=who AND x.permit=permit_id
          AND x.issued_tx<>pg_current_xact_id();
    IF gmi.record_evaluation_source(who,subject,permit_id,status_code,
        size_bytes,finished,0::bigint) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Missing response'; END IF;
    SELECT observed INTO STRICT stamp FROM gmi.evaluation_source_results
        WHERE permit=permit_id;
    RETURN stamp;
END
$result$;
REVOKE ALL ON FUNCTION gmi.{CLOSE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CLOSE} TO gmi_auth_function_owner;
"""
    )
