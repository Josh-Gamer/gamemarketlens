"""SC153. Count the prior two answers without posting their cost again.

The case link checks the old book before the second ticket exists. The panel
can count those answers only after the new second ticket has closed.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import evaluation_sequence
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _panel(sql: str, study: str, lane: str) -> str:
    # Keep the existing first-lane proof. Only an approved comparison case
    # can have a second prefix. Never credit lane 2 to its own earlier lanes.
    first = evaluation_sequence._earlier(study, lane)
    return replace_once(
        sql,
        first,
        first
        + f"""
            +coalesce((
                SELECT gmi.evaluation_prefix_count(p_owner,second_lane.ticket)
                FROM gmi.evaluation_tickets second_lane
                JOIN gmi.evaluation_tickets root ON root.study=second_lane.study
                    AND root.lane=1
                JOIN gmi.evaluation_drafts carried ON carried.ticket=root.ticket
                    AND carried.comparison_retry AND carried.approved=root.stopped
                WHERE {lane}=0 AND second_lane.study={study}
                    AND second_lane.lane=2 AND second_lane.stopped IS NOT NULL),0)""",
    )


def control(sql: str) -> str:
    return _panel(sql, "p_study", "p_lane")


def money(sql: str) -> str:
    return _panel(sql, "w.study", "w.lane")


def _resume(packet: str) -> str:
    return f"(({packet}#>'{{continuation,lookup_retry}}' ? 'comparison') IS TRUE)"


def enter(sql: str) -> str:
    # SC152 already prices position 3 for the original continuation.
    return replace_once(
        sql,
        "position_no:=CASE WHEN k=0 THEN 24 ELSE 1 END;",
        f"""position_no:=CASE WHEN k=0 THEN 24
        WHEN k=2 AND {_resume("packet")} THEN 3 ELSE 1 END;""",
    )


def link(sql: str) -> str:
    return replace_once(
        sql,
        f"roster.samples[2],\n            1,{charges()[0]}::bigint)",
        f"""roster.samples[2],
            CASE WHEN {_resume("wire")} THEN 3 ELSE 1 END,
            CASE WHEN {_resume("wire")} THEN {charges()[2]}::bigint
                 ELSE {charges()[0]}::bigint END)""",
    )


# Research and total are already net of the two settlements. The per-sample
# phase for positions 1-3 is not. Read the real costs under the same pin as
# the history fence, including when the new ticket crosses midnight.
_PHASE = """
    IF period.lo=1 AND subject=roster.samples[2] AND EXISTS (
        SELECT FROM gmi.evaluation_tickets root
        JOIN gmi.evaluation_drafts d ON d.ticket=root.ticket AND d.comparison_retry
        WHERE root.study=study_id AND root.lane=1)
    THEN
        IF pos<>3 THEN RETURN false; END IF;
        SELECT section+sum(x.consumed) INTO section
        FROM gmi.evaluation_packets k
        JOIN gmi.evaluation_plans p ON p.study=k.study AND p.owner_id=who
            AND p.seal=encode(sha256(k.packet),'hex') AND p.withdrawn IS NULL
            AND p.deadline>clock_timestamp() AND p.trial_id=roster.trial_id
        CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
            #>'{continuation,lookup_retry,comparison}' pin OFFSET 0) cmp
        JOIN gmi.evaluation_positions v ON v.ticket=(cmp.pin->>'ticket')::uuid
            AND v.sample=(cmp.pin->>'sample')::uuid AND v.position=v.slot
        JOIN gmi.evaluation_results x ON x.operation=v.operation AND x.state='answered'
        WHERE k.study=study_id
        GROUP BY cmp.pin
        HAVING array_agg(v.slot ORDER BY v.slot)=ARRAY[1,2]
           AND jsonb_agg(v.operation ORDER BY v.slot)=cmp.pin->'operations'
           AND sum(x.consumed)=(cmp.pin->>'consumed')::bigint
           AND sum(x.consumed)>0;
        IF section IS NULL THEN RETURN false; END IF;
    END IF;
    """


def phase(sql: str) -> str:
    anchor = "RETURN (due <="
    return replace_once(sql, anchor, f"{_PHASE}{anchor}")
