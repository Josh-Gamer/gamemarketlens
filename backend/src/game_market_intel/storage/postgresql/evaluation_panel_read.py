"""Narrow server read of the two recorded research lanes for R2.

The old blind lane contributes only one ledger record, its checks and a
withdrawal. No entry, ballot, raw supplier ID or source body is selectable
from that lane. A second transaction can request digests only.
"""

from game_market_intel.storage.postgresql import (
    evaluation_panel_history,
    evaluation_snapshot,
    evaluation_statement,
)
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _ROUTES,
    authenticated,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

READ = "study_panel_research(uuid,uuid,text,text,uuid,text,text,text,boolean)"
_ENTER = next(route for route in _ROUTES if route.name == "enter")


def _snapshot() -> str:
    # Keep the journal projection in sync with the canonical worker reader.
    rows = replace_once(
        evaluation_snapshot.frame_rows(cited=True),
        "s.section,s.lane,s.idx,s.info,s.body",
        """
        origin||s.section,s.lane,s.idx,s.info,
        CASE WHEN p_bodies IS TRUE THEN s.body ELSE sha256(s.body) END""",
    )
    return f"""
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=original_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.withdrawn IS NOT NULL AND p.withdrawn=r.stopped
          AND encode(sha256(k.packet),'hex')=p.seal AND r.approval=approved
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
        WHERE t.lane BETWEEN 1 AND lim AND t.stopped IS NOT NULL
    ), {rows}
    IF NOT FOUND THEN RAISE EXCEPTION 'No closed research'; END IF;"""


def _accounting() -> str:
    # Project only exact addresses. Bind their actual ticket and immutable
    # roster independently, including that of each failed prior result.
    records = replace_once(
        evaluation_statement.PROJECTION,
        "WHERE t.study=:study AND t.owner_id=:owner AND t.approval=:approval",
        "WHERE v.operation=a.operation AND t.owner_id=p_owner",
    )
    return f"""
    RETURN QUERY WITH source AS MATERIALIZED (
        SELECT page AS doc,page->'continuation' AS link,b.ticket AS second_ticket,
            r.samples[2] AS sample
        FROM gmi.evaluation_tickets b JOIN gmi.evaluation_rosters r USING(study)
        WHERE b.study=prior_study AND b.lane=2
    ), addresses AS MATERIALIZED (
        {evaluation_panel_history._ADDRESSES}
        UNION ALL SELECT held
    )
    SELECT CASE WHEN w.lane=0 THEN 'panel' ELSE 'research' END,w.lane,v.position,
        jsonb_build_object('record',item.record,'ticket',to_jsonb(w)-'study',
            'trial',p.trial_id,'seal',p.seal,'budget',r.budget,'recorded',x.recorded,
            'checks',coalesce((
                SELECT jsonb_agg(to_jsonb(c) ORDER BY CASE c.reason WHEN 'admit' THEN 0
                    WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2 ELSE 3 END)
                FROM gmi.evaluation_risk_checks c WHERE c.ticket=w.ticket
                    AND (c.operation=v.operation OR (w.lane=0 AND c.reason='admit'))
            ),'[]'::jsonb))
        || CASE WHEN w.lane=0 THEN
            jsonb_build_object('withdrawn',p.withdrawn,'heads',heads,
                'unresolved',jsonb_build_array(held),'new_evidence',false)
           ELSE '{{}}'::jsonb END,NULL::bytea
    FROM addresses a JOIN gmi.evaluation_positions v USING(operation)
    JOIN gmi.evaluation_tickets w USING(ticket)
    JOIN gmi.evaluation_plans p USING(study)
    JOIN gmi.evaluation_rosters r USING(study)
    LEFT JOIN gmi.evaluation_results x USING(operation)
    CROSS JOIN LATERAL ({records}) item
    WHERE p.owner_id=p_owner AND r.owner_id=p_owner
      AND ((w.lane IN (1,2) AND v.operation<>held)
           OR (w.lane=0 AND w.ticket=prior_task AND v.operation=held));
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n<>50 THEN RAISE EXCEPTION 'Incomplete research statement'; END IF;"""


_AUTHORITY = """
    SELECT g.old_study,g.old_task,g.deadline,g.research_paid,
           convert_from(k.packet,'UTF8')::jsonb,old_first.study,
           jsonb_build_array(pointer.binding,pair.head),blind.binding,
           att.pin,source.pin,old_second.stopped,pointer.stopped,blind.opens
        INTO STRICT prior_study,prior_task,cutoff,amount,page,first_study,
            heads,prior_binding,signature,first_pin,second_end,first_end,opened
    FROM gmi.evaluation_panel_r2 g
    JOIN gmi.evaluation_packets k ON k.study=g.old_study
    JOIN gmi.evaluation_tickets old_first ON old_first.ticket::text=
        convert_from(k.packet,'UTF8')::jsonb#>>'{continuation,sealed,ticket}'
        AND old_first.lane=1 AND old_first.stopped IS NOT NULL
    JOIN gmi.evaluation_attestations source ON source.ticket=old_first.ticket
        AND source.pin=encode(sha256(source.document),'hex')
    JOIN gmi.evaluation_tickets pointer ON pointer.study=g.old_study AND pointer.lane=1
    JOIN gmi.evaluation_tickets old_second ON old_second.study=g.old_study
        AND old_second.lane=2
    JOIN gmi.evaluation_entries pair ON pair.ticket=old_second.ticket
        AND pair.kind='pair' AND pair.position=23
    JOIN gmi.evaluation_attestations att ON att.ticket=old_second.ticket
    JOIN gmi.evaluation_tickets blind ON blind.ticket=g.old_task
    JOIN gmi.evaluation_decisions d ON d.study=g.study AND d.lane=0
        AND d.decided<=clock_timestamp()
    WHERE g.owner_id=p_owner AND g.study=p_study AND g.seal=p_seal
      AND g.ticket=p_task AND g.history_pin=p_history AND g.release=p_release
      AND g.projection_pin=p_projection AND g.ledger_pin=p_ledger
      AND clock_timestamp()<g.deadline AND gmi.evaluation_policy_active() IS TRUE
      AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets t WHERE t.study=g.study
          AND t.lane=0 AND (t.ticket<>p_task OR t.deadline<=clock_timestamp()
              OR NOT EXISTS (SELECT FROM gmi.model_queue q WHERE q.kind='experiment'
                  AND q.operation_id=t.ticket AND q.owner_user_id=g.owner_id
                  AND q.session_id=current_setting('app.password_session_id')::uuid
                  AND q.credential_digest=decode(current_setting(
                      'app.password_credential_digest'),'hex')
                  AND q.session_policy=current_setting(
                      'app.password_policy_version'))));
"""


def gateway() -> str:
    return f"""
CREATE FUNCTION gmi.study_panel_research(p_owner uuid,p_study uuid,p_seal text,
    p_release text,p_task uuid,p_history text,p_projection text,p_ledger text,
    p_bodies boolean)
RETURNS TABLE(section_name text,lane_no integer,item_no integer,info_out jsonb,
    body_out bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4 AS $research$
DECLARE
    prior_study uuid; prior_task uuid; first_study uuid; original_study uuid;
    held uuid; page jsonb; heads jsonb; prior_binding text; approved text;
    signature text; first_pin text; n integer; lim integer; origin text;
    cutoff timestamptz; amount bigint; second_end timestamptz;
    first_end timestamptz; opened timestamptz;
BEGIN
    IF pg_current_xact_id_if_assigned() IS NOT NULL OR p_bodies IS NULL
    THEN RAISE EXCEPTION 'Independent read required'; END IF;
{authenticated(_ENTER)}
{_AUTHORITY}
    held:=gmi.evaluation_panel_prior(p_owner,p_study,p_task);
    IF held IS NULL THEN RAISE EXCEPTION 'Unverified history'; END IF;
    RETURN QUERY SELECT 'binding'::text,0,0,jsonb_build_object(
        'seal',encode(sha256(k.packet),'hex'),'binding',prior_binding,
        'paid',amount,'signatures',jsonb_build_array(first_pin,signature),
        'closed',jsonb_build_array(first_end,second_end),'opened',opened,
        'withdrawn',p.withdrawn,'heads',heads),NULL::bytea
        FROM gmi.evaluation_packets k JOIN gmi.evaluation_plans p USING(study)
        WHERE p.study=prior_study;
    FOR lim IN 1..2 LOOP
        original_study:=CASE WHEN lim=1 THEN first_study ELSE prior_study END;
        origin:=CASE WHEN lim=1 THEN 'first_' ELSE 'second_' END;
        SELECT r.approval INTO STRICT approved FROM gmi.evaluation_rosters r
            WHERE r.study=original_study AND r.owner_id=p_owner;
        {_snapshot()}
    END LOOP;
{_accounting()}
    IF clock_timestamp()>=cutoff
       OR gmi.evaluation_panel_prior(p_owner,p_study,p_task) IS DISTINCT FROM held
    THEN RAISE EXCEPTION 'Expired or changed panel custody'; END IF;
END
$research$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""
