"""SC155. Re-authorize a sealed comparison without any source transport.

Every entry uses the original lease, prefix and independent rights fences.
Only the authenticated reader can see the previous projection. An Operator
accepts the new-use proof, never the historical proposal or a new acquisition.
"""

from game_market_intel.storage.postgresql import (
    citation_handoff,
    observer_reference_sql,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def path(sql: str) -> str:
    anchor = "            RETURN result[11:14];"
    return replace_once(
        sql,
        anchor,
        """            IF (packet#>'{continuation,lookup_retry}') ? 'dispatch_retry'
            THEN
                IF packet#>>'{continuation,lookup_retry,dispatch_retry}' IS NULL
                    OR packet#>>'{continuation,lookup_retry,citation_retry}' IS NULL
                THEN RAISE EXCEPTION 'Missing registration history'; END IF;
                RETURN ARRAY[]::integer[];
            END IF;
"""
        + anchor,
    )


# The prefix gate already checks the identically owned closed plan and its
# exact release. Rebind the selected group at each read and endorsement.
_MATERIAL = (
    citation_handoff.signed(observer_reference_sql._SIGNED)
    + """
        JOIN gmi.evaluation_entries root_mark ON root_mark.ticket=live.ticket
          AND root_mark.seq=1 AND root_mark.kind='collection'
          AND root_mark.prior=fresh_z.prior AND root_mark.evidence=fresh_z.proof
          AND root_mark.recorded>=decision.approved
          AND root_mark.recorded<fresh_z.checked+interval '180 seconds'
        JOIN gmi.evaluation_plans old_case ON old_case.seal=
            convert_from(k.packet,'UTF8')::jsonb#>>'{continuation,lookup_retry,dispatch_retry}'
          AND old_case.owner_id=reg.owner_id AND old_case.trial_id=reg.trial_id
          AND old_case.withdrawn<=reg.opens AND auth.dispatch_retry
        JOIN gmi.evaluation_tickets predecessor ON predecessor.study=old_case.study
          AND predecessor.lane=2 AND predecessor.stopped=old_case.withdrawn
        JOIN gmi.evaluation_entries comparison ON comparison.ticket=predecessor.ticket
          AND comparison.kind='strategy' AND comparison.position=2 AND comparison.seq=2
        JOIN gmi.evaluation_source_proposals former ON former.ticket=predecessor.ticket
          AND former.kind=comparison.kind AND former.prior=comparison.prior
          AND former.proof=comparison.evidence
        JOIN gmi.evaluation_source_endorsements note ON note.prior=former.prior
          AND note.accepted_tx<>former.issued_tx
          AND note.approved BETWEEN former.proposed AND comparison.recorded
        JOIN gmi.evaluation_projections stored ON stored.ticket=predecessor.ticket
          AND stored.prior=comparison.prior AND stored.slot=54
          AND stored.recorded<=former.checked
          AND former.inventory=encode(sha256(convert_to(
              '54/'||encode(stored.checksum,'hex'),'UTF8')),'hex')
"""
)


def matching(sql: str) -> str:
    """Both proposed and accepted references require the old signed trace."""
    anchor = "    root:=p_kind='collection';\n    IF root AND lane_number=2 AND"
    return replace_once(
        sql,
        anchor,
        f"""    root:=p_kind='collection';
    IF NOT root AND lane_number=2
        AND gmi.evaluation_source_steps(subject)=ARRAY[]::integer[]
    THEN
        SELECT former.inventory INTO STRICT material
        {_MATERIAL}
        WHERE live.ticket=p_task AND live.study=p_study AND live.lane=2
          AND live.binding=p_bound AND live.stopped IS NULL AND reg.owner_id=p_owner
          AND win.sample=subject AND auth.rights=p_rights AND win.stopped_at IS NULL
          AND root_mark.head=p_head AND root_mark.recorded<=p_checked
          AND gmi.evaluation_tip(p_task)=p_head AND former.receipt=p_receipt
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=subject)
          AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=p_task);
        started:=p_checked;
        stamp:=clock_timestamp();
        IF started IS NULL OR started>stamp
           OR stamp>=least(stop_at,started+interval '180 seconds')
        THEN RAISE EXCEPTION 'Expired comparison use'; END IF;
    ELSIF root AND lane_number=2 AND""",
    )


def checkpoint(sql: str) -> str:
    anchor = "    IF tag IN ('collection','strategy') THEN"
    return replace_once(
        sql,
        anchor,
        f"""    IF t.lane=2 AND tag='strategy'
        AND gmi.evaluation_source_steps(target_id)=ARRAY[]::integer[]
    THEN
        IF cnt<>2 OR payload IS DISTINCT FROM convert_to(proof,'UTF8')
           OR EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=target_id)
           OR EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=task)
        THEN RAISE EXCEPTION 'Unexpected comparison work'; END IF;
        SELECT replacement.checked INTO STRICT stamp
        {_MATERIAL}
        JOIN gmi.evaluation_source_proposals replacement
          ON replacement.ticket=live.ticket AND replacement.kind='strategy'
          AND replacement.prior=root_mark.head AND replacement.rights=auth.rights
          AND replacement.receipt=former.receipt AND replacement.proof=$9
          AND replacement.inventory=former.inventory
          AND replacement.checked>=root_mark.recorded
        JOIN gmi.evaluation_source_endorsements accepted
          ON accepted.prior=replacement.prior
          AND accepted.approved BETWEEN replacement.proposed AND clock_timestamp()
          AND accepted.accepted_tx<>replacement.issued_tx
          AND accepted.accepted_tx<>pg_current_xact_id()
        WHERE live.ticket=task AND live.study=t.study AND live.lane=2
          AND live.binding=bound AND live.stopped IS NULL AND reg.owner_id=who
          AND win.sample=target_id AND win.stopped_at IS NULL
          AND root_mark.head=expected;
        UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
          WHERE sample=target_id AND study=t.study AND stopped_at IS NULL;
        IF NOT FOUND THEN RAISE EXCEPTION 'Source use closed'; END IF;
        final_head:=gmi.evaluation_put(task,expected,tag,2,proof,payload);
        IF clock_timestamp()>=least(t.deadline,stamp+interval '180 seconds')
        THEN RAISE EXCEPTION 'Late comparison use mark'; END IF;
        RETURN final_head;
    END IF;
{anchor}""",
    )


def reader(sql: str) -> str:
    """Append the authenticated projection to the same sealed root read."""
    anchor = "THEN RAISE EXCEPTION 'Incomplete comparison reference'; END IF;"
    return replace_once(
        sql,
        anchor,
        f"""{anchor}
            IF gmi.evaluation_source_steps(subject)=ARRAY[]::integer[] THEN
                RETURN QUERY SELECT stored.slot,stored.content
                {_MATERIAL}
                WHERE live.ticket=p_task AND live.study=p_study AND live.lane=2
                  AND live.binding=p_bound AND live.stopped IS NULL
                  AND reg.owner_id=p_owner AND auth.rights=p_rights
                  AND win.sample=subject AND root_mark.head=p_mark
                  AND root_mark.evidence=p_proof AND root_mark.recorded=sealed
                  AND stored.checksum=sha256(stored.content);
                GET DIAGNOSTICS found_count=ROW_COUNT;
                IF found_count<>1 OR p_until<=clock_timestamp()
                   OR gmi.evaluation_fence(p_owner,p_task,p_bound,p_agent,p_epoch,
                       p_token,p_head) IS DISTINCT FROM true
                THEN RAISE EXCEPTION 'Incomplete prior review'; END IF;
            END IF;""",
    )
