"""Count verified prior positions without posting their costs a second time.

Transform the verified predecessor definitions. Keep checks on every physical
row and on the currently authorized ticket. Neither charges nor settlement
operations are generated for references.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def _earlier(study: str, lane: str) -> str:
    """Only the finished first research lane can carry prior positions."""
    return f"""coalesce((
            SELECT gmi.evaluation_prefix_count(p_owner,first_lane.ticket)
            FROM gmi.evaluation_tickets first_lane
            WHERE first_lane.study={study} AND first_lane.lane=1
                AND first_lane.stopped IS NOT NULL AND {lane}<>1),0)"""


def control(sql: str) -> str:
    return replace_once(
        sql,
        "<>23*(CASE WHEN p_lane=0 THEN n ELSE p_lane-1 END)",
        f"""+{_earlier("p_study", "p_lane")}
                  <> 23*(CASE WHEN p_lane=0 THEN n ELSE p_lane-1 END)""",
    )


def money(sql: str) -> str:
    sql = replace_once(
        sql,
        "<>v.position-1",
        "+gmi.evaluation_prefix_count(p_owner,p_ticket)<>v.position - 1",
    )
    return replace_once(
        sql,
        "AND x.state IN ('answered','skipped'))<>\n                 23*",
        f"""AND x.state IN ('answered','skipped'))
             +{_earlier("w.study", "w.lane")}<>23*""",
    )


def budget(sql: str) -> str:
    # The new batch and research ceilings already exclude old spend. The
    # per-subject phase ceiling includes it, even across a UTC day change.
    return replace_once(
        sql,
        "RETURN (due<=(cfg->'items'->>(pos-1))::bigint",
        """IF period.lo=1 AND subject=roster.samples[1] THEN
        section:=section+coalesce((
          SELECT sum(r.consumed)
          FROM gmi.evaluation_tickets first_lane
          JOIN gmi.evaluation_prefixes x ON x.ticket=first_lane.ticket
          JOIN gmi.evaluation_results r ON r.operation IN (x.first_op,x.second_op)
          WHERE first_lane.study=study_id AND first_lane.lane=1),0);
    END IF;
    RETURN (due <= (cfg->'items'->>(pos-1))::bigint""",
    )


def prepare(sql: str) -> str:
    return replace_once(
        sql,
        "WHERE ticket=task)<>pos-1",
        """WHERE ticket=task)
          +gmi.evaluation_prefix_count(who,task)<>pos - 1""",
    )


def checkpoint(sql: str) -> str:
    # Collection is always numbered zero. Count physical rows first to
    # detect an unfinished operation before adding any prior positions.
    return replace_once(
        sql,
        """IF required IS NULL OR cnt<>required OR cnt<>(
        SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)
    THEN RAISE EXCEPTION 'Not a completed prefix'; END IF;""",
        """IF cnt<>(SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)
    THEN RAISE EXCEPTION 'Unsettled position'; END IF;
    IF tag<>'collection' THEN
        cnt:=cnt+gmi.evaluation_prefix_count(who,task);
    END IF;
    IF required IS NULL OR cnt<>required
    THEN RAISE EXCEPTION 'Not a completed prefix'; END IF;""",
    )


def attest(sql: str) -> str:
    sql = replace_once(
        sql,
        "WHERE ticket=p_task)=3",
        "WHERE ticket=p_task)+gmi.evaluation_prefix_count(p_owner,p_task)=3",
    )
    return replace_once(
        sql,
        "WHERE ticket=p_task AND state='answered')=3",
        """WHERE ticket=p_task AND state='answered')
            +gmi.evaluation_prefix_count(p_owner,p_task)=3""",
    )
