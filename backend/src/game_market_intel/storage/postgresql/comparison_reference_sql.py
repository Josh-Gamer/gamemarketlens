"""SC153. One accepted review turn after a verified, paid comparison prefix."""

from game_market_intel.storage.postgresql import observer_reference_sql
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_PIN = "'{continuation,lookup_retry,comparison}'"


def _paid(study: str) -> str:
    # Only migration-owned variable names. The enclosing fence has validated
    # the immutable packet and the independently committed first-lane link.
    return f"""EXISTS (
        SELECT FROM gmi.evaluation_packets a2
        WHERE a2.study={study} AND jsonb_typeof(
            convert_from(a2.packet,'UTF8')::jsonb#>{_PIN})='object')"""


def path(sql: str) -> str:
    return replace_once(
        sql,
        "RETURN result[9:14];",
        f"""IF packet#>{_PIN} IS NOT NULL THEN
            IF packet#>>'{{continuation,lookup_retry,comparison,version}}'
                IS DISTINCT FROM 'comparison-prefix-v1'
            THEN RAISE EXCEPTION 'Unknown comparison route'; END IF;
            RETURN result[11:14];
        END IF;
        RETURN result[9:14];""",
    )


def claim(sql: str) -> str:
    """Use the existing 180s branch also on the new second-lane strategy head."""
    condition = "(t.lane=1 AND j.kind='collection' AND j.position=0)"
    # Only a fenced renewal or the guarded pickup can have replaced the
    # locked lease in this same transaction. A fresh study_claim after expiry
    # cannot take over an already accepted head, even with a valid session.
    anchor = "    token:=gen_random_uuid();"
    sql = replace_once(
        sql,
        anchor,
        f"""    IF t.lane=2 AND {_paid("t.study")} AND EXISTS (
        SELECT FROM gmi.evaluation_comparison_tasks a
        WHERE a.ticket=task AND a.head=gmi.evaluation_tip(task)
          AND (a.auth_until<=clock_timestamp() OR NOT EXISTS (
              SELECT FROM gmi.evaluation_leases v
              WHERE v.ticket=task AND v.fence=l.fence
                AND v.xmin=pg_current_xact_id()::xid)))
    THEN RAISE EXCEPTION 'Comparison requires guarded pickup'; END IF;
{anchor}""",
    )
    return replace_once(
        sql,
        condition,
        f"""{condition}
                OR (t.lane=2 AND j.kind='collection' AND j.position=0
                    AND {_paid("t.study")})""",
    )


def issue(sql: str) -> str:
    """An acknowledgement must be durable before any new external contact."""
    anchor = "    IF gmi.fence_evaluation_source(who,w.study,w.sample,w.approval,pos,"
    return replace_once(
        sql,
        anchor,
        f"""    IF {_paid("w.study")} AND (
        pos NOT BETWEEN 54 AND 57 OR NOT EXISTS (
            SELECT FROM gmi.evaluation_comparison_tasks a
            WHERE a.ticket=task AND a.head=expected
              AND coalesce(a.resume_epoch,a.generation)+1=gen
              AND a.accepted<=clock_timestamp() AND a.auth_until>clock_timestamp()
              AND a.xmin<>pg_current_xact_id()::xid
        ))
    THEN RAISE EXCEPTION 'Missing committed comparison acceptance'; END IF;
{anchor}""",
    )


def matching(sql: str) -> str:
    """An inherited response pair has no local response at position two."""
    anchor = "(lane_number>1 AND kind='response' AND position=2)"
    return replace_once(
        sql,
        anchor,
        f"""(lane_number=2 AND kind='collection' AND position=0
                     AND {_paid("p_study")})
                 OR ({anchor} AND NOT {_paid("p_study")})""",
    )


def endorse(sql: str) -> str:
    return replace_once(
        matching(sql),
        "(CASE WHEN lane_number=1 THEN 2 ELSE 0 END)",
        f"(CASE WHEN lane_number=1 OR (lane_number=2 AND {_paid('p_study')})"
        " THEN 2 ELSE 0 END)",
    )


def reader(sql: str) -> str:
    """Attach two settled replies and two projections to the authorized root.

    The new signed collection is mandatory even though both old responses
    were paid. No old provider request or original provider payload is needed.
    Both old entries and the two unsigned projections remain immutable.
    """
    anchor = "THEN RAISE EXCEPTION 'Incomplete or expired citation'; END IF;"
    prior = "predecessor.seal=node->>'prior_seal'"
    position = "v.ticket=e.ticket AND v.slot=e.position"
    checksum = "e.checksum=encode(sha256(e.content),'hex')"
    return replace_once(
        sql,
        anchor,
        f"""{anchor}
        IF {_paid("p_study")} THEN
            RETURN QUERY SELECT saved.slot,saved.body
            {observer_reference_sql._SIGNED}
            CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
                #>{_PIN} node) paid
            JOIN gmi.evaluation_tickets prior_case
              ON prior_case.ticket::text=node->>'ticket'
              AND prior_case.lane=2 AND prior_case.stopped<live.opens
            JOIN gmi.evaluation_plans predecessor
              ON predecessor.study=prior_case.study AND predecessor.owner_id=p_owner
              AND predecessor.trial_id=reg.trial_id AND {prior}
              AND predecessor.withdrawn=prior_case.stopped
            CROSS JOIN LATERAL (
                SELECT e.position AS slot,e.content AS body
                  FROM gmi.evaluation_entries e
                  JOIN gmi.evaluation_positions v ON {position}
                  JOIN gmi.evaluation_results r ON r.operation=v.operation
                  WHERE e.ticket=prior_case.ticket AND e.kind='response'
                    AND e.position IN (1,2) AND e.seq=1+3*e.position
                    AND v.operation::text=node->'operations'->>(e.position-1)
                    AND v.sample::text=node->>'sample'
                    AND r.state='answered' AND e.evidence=r.evidence
                    AND e.checksum=r.evidence AND {checksum}
                    AND e.recorded<=prior_case.stopped
                UNION ALL
                SELECT d.slot,d.content FROM gmi.evaluation_projections d
                  WHERE d.ticket=prior_case.ticket AND d.sample::text=node->>'sample'
                    AND d.slot IN (52,53) AND d.prior=node->>'head'
                    AND d.recorded<=prior_case.stopped AND d.checksum=sha256(d.content)
                    AND encode(d.checksum,'hex')=node->'checksums'->>(d.slot-52)
            ) saved
            WHERE live.ticket=p_task AND live.study=p_study AND live.lane=2
              AND live.binding=p_bound AND live.stopped IS NULL AND reg.owner_id=p_owner
              AND win.sample=subject AND fresh_z.prior=expected AND auth.rights=p_rights
              AND fresh_z.proof=p_proof AND decision.approved<=sealed
              AND auth.comparison_retry AND (node->>'until')::timestamptz=auth.expires
            ORDER BY saved.slot;
            GET DIAGNOSTICS found_count=ROW_COUNT;
            IF found_count<>4 OR p_until<=clock_timestamp()
               OR gmi.evaluation_fence(p_owner,p_task,p_bound,p_agent,p_epoch,
                   p_token,p_head) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Incomplete comparison reference'; END IF;
        END IF;""",
    )
