"""Restricted consistent snapshot for an independently approved worker.

The authenticated entry point must verify deployment and restrict access to
the current batch before calling this internal reader. Never return its
rows, model answers or reviewer material to an ordinary product endpoint.
"""

from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION

READ = "evaluation_snapshot(uuid,uuid,text,text)"


def _records() -> str:
    """Reuse the exact independent statement, with its three typed parameters."""
    sql = PROJECTION
    for key, name in (
        (":study", "p_study"),
        (":owner", "p_owner"),
        (":approval", "approved"),
    ):
        if sql.count(key) != 1:
            raise ValueError("Review the changed statement.")
        sql = sql.replace(key, name)
    return sql


def frame_rows(*, cited: bool = False) -> str:
    """Read the same bounded records for one already-authorized roster."""
    records = _records()
    if cited:
        if records.count("p_study") != 1:
            raise ValueError("Changed historical scope.")
        records = records.replace("p_study", "original_study")
    return f"""positions AS MATERIALIZED (
        SELECT t.lane,v.* FROM tickets t JOIN gmi.evaluation_positions v USING(ticket)
    ), statement_rows AS MATERIALIZED ({records}
    ), rows AS (
        SELECT 'packet'::text AS section,-1 AS lane,0 AS idx,
            jsonb_build_object('scope',scope,'seal',seal,'day',day_receipt,
              'tickets',(SELECT count(*) FROM tickets),
              'positions',(SELECT count(*) FROM positions),
              'contacts',(SELECT count(*) FROM gmi.evaluation_contacts
                  JOIN positions USING(operation))) AS info,packet AS body
            FROM roster
        UNION ALL
        SELECT 'ticket',t.lane,0,jsonb_build_object('ticket',to_jsonb(t)-'study',
            'head',coalesce((SELECT e.head FROM gmi.evaluation_entries e
               WHERE e.ticket=t.ticket ORDER BY e.seq DESC LIMIT 1),t.binding),
            'entries',(SELECT count(*) FROM gmi.evaluation_entries e
               WHERE e.ticket=t.ticket)),NULL FROM tickets t
        UNION ALL
        SELECT 'entry',t.lane,e.seq,jsonb_build_object(
            'ticket',e.ticket,'seq',e.seq,'kind',e.kind,'position',e.position,
            'prior',e.prior,'evidence',e.evidence,'checksum',e.checksum,'head',e.head,
            'recorded',e.recorded,'worker',e.worker,'generation',e.generation),
            e.content FROM tickets t JOIN gmi.evaluation_entries e USING(ticket)
        UNION ALL
        SELECT 'record',p.lane,p.position,s.record,NULL FROM statement_rows s
            JOIN positions p ON p.operation=(s.record->>'operation')::uuid
        UNION ALL
        SELECT 'check',t.lane,coalesce(v.position*3,0)+CASE c.reason
            WHEN 'admit' THEN 0 WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2 ELSE 3 END,
            to_jsonb(c),NULL FROM gmi.evaluation_risk_checks c
            JOIN tickets t USING(ticket) LEFT JOIN positions v USING(operation)
        UNION ALL
        SELECT 'contact',v.lane,v.position*31+c.ordinal,
            to_jsonb(c)-'transition_xid',NULL FROM gmi.evaluation_contacts c
            JOIN positions v USING(operation)
    ) SELECT s.section,s.lane,s.idx,s.info,s.body FROM rows s
        ORDER BY s.lane=0,s.lane,s.section,s.idx;"""


def definitions() -> str:
    return f"""
CREATE FUNCTION gmi.evaluation_snapshot(
    p_owner uuid,p_study uuid,p_seal text,p_release text
) RETURNS TABLE(section text,lane_no integer,item_no integer,info jsonb,body bytea)
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $snapshot$
DECLARE
    approved text;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
           nullif(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR p_release IS NULL OR p_release !~ '^[a-f0-9]{{40}}$'
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
    THEN RAISE EXCEPTION 'Study custody unavailable'; END IF;
    SELECT r.approval INTO STRICT approved FROM gmi.evaluation_rosters r
        JOIN gmi.evaluation_plans p USING(study)
        JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_mandates m USING(study)
        WHERE r.study=p_study AND r.owner_id=p_owner AND p.owner_id=p_owner
          AND p.trial_id=r.trial_id AND m.trial_id=r.trial_id AND m.owner_id=p_owner
          AND p.seal=p_seal AND p.scope=m.scope AND p.seal=m.seal
          AND m.budget=r.budget AND p.day_receipt IS NOT DISTINCT FROM r.day_receipt
          AND m.deadline=r.deadline AND p.deadline=r.deadline
          AND p.withdrawn IS NULL AND r.stopped IS NULL
          AND r.deadline>clock_timestamp() AND gmi.private_research_member(
              p_owner,r.trial_id) IS TRUE
          AND encode(sha256(k.packet),'hex')=p_seal
          AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release;
    -- One RETURN QUERY, one statement snapshot even in READ COMMITTED.
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=p_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.seal=p_seal AND p.withdrawn IS NULL AND r.stopped IS NULL
          AND r.deadline>clock_timestamp()
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
    ), {frame_rows()}
    IF NOT FOUND THEN RAISE EXCEPTION 'Study closed'; END IF;
END
$snapshot$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_auth_function_owner;
"""
