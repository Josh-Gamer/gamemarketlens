"""SC152. A new review and seal can cite exactly three closed projections.

The plan, first-lane decision and every lease fence validate the full closed
history. Only the separate material reader touches the original contents.
No call, posting, approval or source window belongs to more than one ticket.
"""

from game_market_intel.storage.postgresql.evaluation_gateway import _COMMON
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_OBSERVER = "'{continuation,lookup_retry,observer}'"


def path(sql: str) -> str:
    """Keep the declared protocol. Reduce both headroom and dispatch together."""
    return replace_once(
        sql,
        "    RETURN result;",
        f"""    IF lane_no=2 AND (packet#>{_OBSERVER}) ? 'citation' THEN
        IF result IS DISTINCT FROM ARRAY[42,43,44,45,46,47,48,49,52,53,54,55,56,57]
           OR packet#>>'{{continuation,lookup_retry,observer,citation,version}}'
               IS DISTINCT FROM 'closed-projection-v1'
        THEN RAISE EXCEPTION 'Wrong citation route'; END IF;
        RETURN result[9:14];
    END IF;
    RETURN result;""",
    )


def _explicit(study: str) -> str:
    """Only migration-owned variable names are used in this expression."""
    return f"""EXISTS (
        SELECT FROM gmi.evaluation_packets k WHERE k.study={study}
          AND (convert_from(k.packet,'UTF8')::jsonb#>{_OBSERVER}) ? 'citation')"""


# The SC152 prefix fence validates the old seal, ticket, unsigned proposal,
# eight original permits, checksums, time bounds, custody and owner. Link the
# immutable packet to this active second ticket and its own first-lane decision.
_CITED = f"""
        FROM gmi.evaluation_tickets live
        JOIN gmi.evaluation_packets k ON k.study=live.study
        JOIN gmi.evaluation_tickets first_lane
          ON first_lane.study=live.study AND first_lane.lane=1
        JOIN gmi.evaluation_drafts auth ON auth.ticket=first_lane.ticket
          AND auth.observer_retry AND auth.approved=first_lane.stopped
          AND auth.expires>=live.deadline
        JOIN gmi.evaluation_rosters reg ON reg.study=live.study
          AND reg.stopped IS NULL AND reg.deadline=auth.expires
        JOIN gmi.evaluation_source_windows win ON win.study=live.study
          AND win.sample=reg.samples[2] AND win.owner_id=reg.owner_id
          AND win.trial_id=reg.trial_id AND win.approval=reg.approval
          AND win.deadline=live.deadline AND win.activated_at>=live.opens
        CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
            #>{_OBSERVER} pin) origin
        JOIN gmi.evaluation_source_proposals old_z
          ON old_z.ticket::text=origin.pin->>'ticket' AND old_z.kind='collection'
          AND old_z.proof=origin.pin->>'proposal' AND old_z.prior<>live.binding
          AND old_z.rights<>auth.rights AND old_z.proposed<live.opens
          AND origin.pin#>>'{{citation,version}}'='closed-projection-v1'
          AND (origin.pin#>>'{{citation,until}}')::timestamptz=auth.expires
"""


def _empty(task: str, sample: str) -> str:
    """Before the zero-cost collection mark, no new source work is allowed."""
    return f"""win.stopped_at IS NULL
          AND NOT EXISTS (SELECT FROM gmi.evaluation_entries a WHERE a.ticket={task})
          AND NOT EXISTS (SELECT FROM gmi.evaluation_positions a
              WHERE a.ticket={task})
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan a
              WHERE a.sample={sample})
          AND NOT EXISTS (SELECT FROM gmi.source_turns a
              WHERE a.operation_id={task})"""


def matching(sql: str) -> str:
    """Worker proposal and Operator endorsement verify the same original pins."""
    start = "    root:=p_kind='collection';"
    end = "    THEN RAISE EXCEPTION 'Missing or expired native evidence'; END IF;"
    return replace_once(
        replace_once(
            sql,
            start,
            f"""{start}
    IF root AND lane_number=2 AND {_explicit("p_study")} THEN
        SELECT old_z.inventory INTO STRICT material
        {_CITED}
        WHERE live.ticket=p_task AND live.binding=p_bound AND live.lane=2
          AND live.study=p_study AND live.stopped IS NULL
          AND win.sample=subject AND reg.owner_id=p_owner AND auth.rights=p_rights
          AND old_z.scope=p_scope AND old_z.receipt=p_receipt
          AND old_z.review=p_review AND old_z.proof=p_proof
          AND win.activated_at<=p_checked AND p_head=p_bound
          AND gmi.evaluation_tip(p_task)=p_head
          AND {_empty("p_task", "subject")};
        -- The fresh decision has its own short handoff. The original
        -- acquisition remains closed and is never retimed.
        started:=p_checked;
        stamp:=clock_timestamp();
        IF started>stamp OR stamp>=least(stop_at,started+interval '180 seconds')
        THEN RAISE EXCEPTION 'Expired citation review'; END IF;
    ELSE""",
        ),
        end,
        end + "\n    END IF;",
    )


_SIGNED = (
    _CITED
    + """
        JOIN gmi.evaluation_source_proposals fresh_z
          ON fresh_z.ticket=live.ticket AND fresh_z.kind='collection'
          AND fresh_z.prior=live.binding AND fresh_z.rights=auth.rights
          AND fresh_z.checked>=win.activated_at
          AND fresh_z.scope=old_z.scope AND fresh_z.receipt=old_z.receipt
          AND fresh_z.review=old_z.review AND fresh_z.proof=old_z.proof
          AND fresh_z.inventory=old_z.inventory
        JOIN gmi.evaluation_source_endorsements decision
          ON decision.prior=fresh_z.prior AND decision.approved>=fresh_z.proposed
          AND decision.accepted_tx<>fresh_z.issued_tx
          AND decision.accepted_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
"""
)


def checkpoint(sql: str) -> str:
    """Prioritize a signed citation only for this ticket's first journal mark."""
    anchor = "    IF tag IN ('collection','strategy') THEN"
    return replace_once(
        sql,
        anchor,
        f"""    IF t.lane=2 AND tag='collection' AND {_explicit("t.study")} THEN
        IF expected IS DISTINCT FROM bound OR cnt<>0
           OR payload IS DISTINCT FROM convert_to(proof,'UTF8')
        THEN RAISE EXCEPTION 'Wrong citation mark'; END IF;
        SELECT fresh_z.checked INTO STRICT stamp
        {_SIGNED}
        WHERE live.ticket=task AND live.study=t.study AND live.lane=2
          AND live.binding=expected AND live.stopped IS NULL AND reg.owner_id=who
          AND win.sample=target_id AND fresh_z.proof=$9
          AND decision.approved<=clock_timestamp()
          AND {_empty("task", "target_id")};
        final_head:=gmi.evaluation_put(task,expected,tag,0,proof,payload);
        IF clock_timestamp()>=least(t.deadline,stamp+interval '180 seconds')
        THEN RAISE EXCEPTION 'Late citation mark'; END IF;
        RETURN final_head;
    END IF;
{anchor}""",
    )


def reader(sql: str) -> str:
    """Post-seal read only. Return originals with unchanged identity and time."""
    anchor = "    route:=gmi.evaluation_source_steps(subject);"
    return replace_once(
        sql,
        anchor,
        f"""    IF root AND {_explicit("p_study")} THEN
        RETURN QUERY SELECT d.slot,d.content
        {_SIGNED}
        JOIN gmi.evaluation_projections d ON d.ticket=old_z.ticket
          AND d.sample::text=origin.pin->>'sample' AND d.prior=old_z.prior
          AND d.recorded<=old_z.checked AND d.checksum=sha256(d.content)
        JOIN (VALUES (42,42),(43,46),(47,49)) AS spans(lo,hi) ON spans.lo=d.slot
        WHERE live.ticket=p_task AND live.study=p_study AND live.lane=2
          AND live.binding=p_bound AND live.stopped IS NULL AND reg.owner_id=p_owner
          AND win.sample=subject AND fresh_z.prior=expected AND auth.rights=p_rights
          AND fresh_z.proof=p_proof AND decision.approved<=sealed
          AND sealed<fresh_z.checked+interval '180 seconds'
          AND (d.slot<>47 OR (convert_from(d.content,'UTF8')::jsonb->>'captured')
              ::timestamptz=(origin.pin#>>'{{citation,cutoff}}')::timestamptz)
          AND (SELECT count(*) FROM gmi.evaluation_source_calls c
              JOIN gmi.evaluation_source_results x USING(permit)
              WHERE c.sample=d.sample AND c.slot BETWEEN spans.lo AND spans.hi
                AND c.binding=d.binding AND x.observed<=d.recorded)
              =spans.hi-spans.lo+1
        ORDER BY d.slot;
        GET DIAGNOSTICS found_count=ROW_COUNT;
        IF found_count<>3 OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
           OR p_until<=clock_timestamp()
        THEN RAISE EXCEPTION 'Incomplete or expired citation'; END IF;
        RETURN;
    END IF;
{anchor}""",
    )
