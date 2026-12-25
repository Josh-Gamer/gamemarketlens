"""SC160. Cite two sealed marks and a paid third answer without issuing a request."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_PIN = "'{continuation,lookup_retry,third}'"

# The existing prefix fence verifies both prior signoffs, their clocks, every
# receipt and the original settlement. Write only citations on the new ticket.
# The first *real* worker owns both marks. No invented worker or endorsement.
_BIND = """
    IF saved_third IS NOT NULL AND l.fence IS NULL THEN
        IF gmi.evaluation_tip(task) IS DISTINCT FROM bound
            OR EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=task)
            OR EXISTS (SELECT FROM gmi.evaluation_source_proposals WHERE ticket=task)
        THEN RAISE EXCEPTION 'Different initial comparison state'; END IF;
        UPDATE gmi.evaluation_source_windows AS w SET stopped_at=clock_timestamp()
        FROM gmi.evaluation_rosters r
        WHERE r.study=t.study AND w.study=t.study AND w.sample=r.samples[2]
          AND w.owner_id=who AND w.trial_id=r.trial_id AND w.approval=r.approval
          AND w.activated_at>=t.opens AND w.stopped_at IS NULL
          AND w.deadline=t.deadline AND gmi.evaluation_source_steps(w.sample)='{}'
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan s
              WHERE s.sample=w.sample);
        IF NOT FOUND THEN RAISE EXCEPTION 'Unexpected new acquisition'; END IF;
        cited_head:=gmi.evaluation_put(task,bound,'collection',0,saved_third->>'root',
            convert_to(saved_third->>'root','UTF8'));
        PERFORM gmi.evaluation_put(task,cited_head,'strategy',2,
            saved_third->>'strategy_proof',convert_to(saved_third->>'strategy_proof','UTF8'));
        IF clock_timestamp()>=expiry OR gmi.evaluation_active(who,task,bound)
            IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Expired comparison binding'; END IF;
    END IF;
"""


def claim(sql: str) -> str:
    sql = replace_once(
        sql,
        "token uuid; expiry timestamptz; stamp timestamptz;",
        "token uuid; expiry timestamptz; stamp timestamptz;\n"
        "    saved_third jsonb; cited_head text;",
    )
    sql = replace_once(
        sql,
        "PERFORM gmi.evaluation_prefix_count(who,task);",
        f"""IF gmi.evaluation_prefix_count(who,task)=3 AND t.lane=2 THEN
        SELECT convert_from(k.packet,'UTF8')::jsonb#>{_PIN} INTO STRICT saved_third
        FROM gmi.evaluation_packets k WHERE k.study=t.study;
        IF jsonb_typeof(saved_third) IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Unverified comparison'; END IF;
    END IF;""",
    )
    anchor = "    INSERT INTO gmi.evaluation_leases AS current_lease"
    sql = replace_once(
        sql,
        anchor,
        """    IF saved_third IS NOT NULL THEN
        expiry:=least(expiry,stamp+interval '60 seconds');
    END IF;
"""
        + anchor,
    )
    ret = "    RETURN jsonb_build_object('permit',token,"
    return replace_once(sql, ret, _BIND + ret)


def endorse(sql: str) -> str:
    """The original answer is inherited. The rubric must be newly authorized."""
    anchor = "OR (t.lane=1 AND kind='strategy' AND position=2 AND seq=2"
    return replace_once(
        sql,
        anchor,
        """OR (t.lane=2 AND kind='strategy' AND position=2 AND seq=2
              AND gmi.evaluation_prefix_count(p_owner,p_task)=3
              AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=p_task)
              AND EXISTS (SELECT FROM gmi.evaluation_leases l
                  WHERE l.ticket=p_task AND l.fence>=2)
              AND v#>>'{review,upstream}'=encode(sha256(convert_to(replace(
                  jsonb_build_array('cited-draft-v1',p_seal,v->>'root',
                      evidence,p_head)::text,', ',','),'UTF8')),'hex')
              AND EXISTS (
                  SELECT FROM gmi.evaluation_packets k
                  CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
                      #>'{continuation,lookup_retry,third}' AS pin) material
                  WHERE k.study=p_study AND v->>'root'=material.pin->>'root'
                    AND v#>>'{schedule,version}'='paired-complete-uses-v2'
                    AND v#>>'{schedule,sources}'=material.pin->>'receipt'
                    AND material.pin->>'strategy_proof'=evidence
                    AND v#>>'{schedule,collection}' ~ '^[a-f0-9]{64}$'
                    AND v#>>'{schedule,strategy}' ~ '^[a-f0-9]{64}$'
                    AND v#>>'{schedule,collection}' NOT IN (
                        repeat('0',64),material.pin->>'scope',v#>>'{schedule,strategy}')
                    AND v#>>'{schedule,strategy}'<>repeat('0',64)
              ))
            """
        + anchor,
    )


# Same lease, role, owner, ticket, deadline and transaction checks as the
# original authenticated read. The closed comparison lives on three earlier
# source tickets. Preserve the original reader's order and append slot 3.
_REPLAY = """
    IF root AND EXISTS (
        SELECT FROM gmi.evaluation_tickets first_lane
        JOIN gmi.evaluation_drafts d ON d.ticket=first_lane.ticket
        WHERE first_lane.study=p_study AND first_lane.lane=1 AND d.third_retry)
    THEN
        RETURN QUERY
        WITH permitted AS (
            SELECT convert_from(k.packet,'UTF8')::jsonb#>\
'{continuation,lookup_retry}' pins
            FROM gmi.evaluation_tickets t
            JOIN gmi.evaluation_packets k USING(study)
            JOIN gmi.evaluation_rosters r USING(study)
            JOIN gmi.evaluation_tickets a ON a.study=t.study AND a.lane=1
            JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket AND d.third_retry
            JOIN gmi.evaluation_source_windows w ON w.study=t.study
                AND w.sample=r.samples[2] AND w.approval=r.approval
            JOIN gmi.evaluation_entries j ON j.ticket=t.ticket AND j.seq=2
                AND j.kind='strategy' AND j.position=2 AND j.prior=p_mark
            WHERE t.ticket=p_task AND t.study=p_study AND t.lane=2
              AND t.binding=expected AND t.binding=p_bound AND d.rights=p_rights
              AND p_epoch>=2 AND j.generation=1 AND j.worker<>p_agent
              AND EXISTS (
                  SELECT FROM gmi.evaluation_attestations att
                  WHERE att.ticket=t.ticket AND att.prior=j.head
                    AND att.approved BETWEEN j.recorded AND clock_timestamp()
                    AND att.xmin::text::bigint IS DISTINCT FROM
                        mod(pg_current_xact_id_if_assigned()::text::numeric,4294967296))
              AND EXISTS (SELECT FROM gmi.evaluation_entries s
                  WHERE s.ticket=t.ticket AND s.seq=1 AND s.kind='collection'
                    AND s.position=0 AND s.prior=p_bound AND s.head=p_mark
                    AND s.generation=j.generation AND s.worker=j.worker)
              AND d.approved=a.stopped AND d.expires>=p_until
              AND w.sample=subject AND w.stopped_at<=sealed AND w.owner_id=p_owner
              AND w.trial_id=r.trial_id AND j.recorded>=sealed
              AND j.evidence=convert_from(k.packet,'UTF8')::jsonb
                    #>>'{continuation,lookup_retry,third,strategy_proof}'
        )
        SELECT saved.slot,saved.body FROM permitted
        CROSS JOIN LATERAL (
            SELECT d.slot,d.content AS body,1 AS grp
            FROM gmi.evaluation_projections d
            WHERE d.ticket=(pins#>>'{observer,ticket}')::uuid
              AND d.sample=(pins#>>'{observer,sample}')::uuid
              AND d.prior=pins#>>'{observer,citation,prior}' AND d.slot IN (42,43,47)
              AND d.checksum=sha256(d.content)
              AND encode(d.checksum,'hex')=pins#>'{observer,citation,checksums}'
                  ->>(CASE d.slot WHEN 42 THEN 0 WHEN 43 THEN 1 ELSE 2 END)
            UNION ALL
            SELECT e.position,e.content,2 FROM gmi.evaluation_entries e
            JOIN gmi.evaluation_positions v ON v.ticket=e.ticket AND v.slot=e.position
            JOIN gmi.evaluation_results r ON r.operation=v.operation \
AND r.state='answered'
            WHERE e.ticket=(pins#>>'{comparison,ticket}')::uuid
              AND v.sample=(pins#>>'{comparison,sample}')::uuid
              AND v.operation::text=pins#>'{comparison,operations}'->>(e.position-1)
              AND e.kind='response' AND e.position IN (1,2) AND e.seq=1+3*e.position
              AND e.checksum=r.evidence AND e.evidence=r.evidence
              AND e.checksum=encode(sha256(e.content),'hex')
            UNION ALL
            SELECT d.slot,d.content,3 FROM gmi.evaluation_projections d
            WHERE d.ticket=(pins#>>'{comparison,ticket}')::uuid
              AND d.sample=(pins#>>'{comparison,sample}')::uuid
              AND d.prior=pins#>>'{comparison,head}' AND d.slot IN (52,53)
              AND d.checksum=sha256(d.content)
              AND encode(d.checksum,'hex')=pins#>'{comparison,checksums}'->>(d.slot-52)
            UNION ALL
            SELECT d.slot,d.content,4 FROM gmi.evaluation_projections d
            JOIN gmi.evaluation_tickets prev ON prev.ticket=d.ticket AND prev.lane=2
            JOIN gmi.evaluation_plans p ON p.study=prev.study AND p.owner_id=p_owner
            JOIN gmi.evaluation_entries j ON j.ticket=prev.ticket AND j.seq=2
                AND j.kind='strategy' AND j.prior=d.prior AND j.recorded>=d.recorded
            WHERE p.seal=pins->>'dispatch_retry' AND p.withdrawn=prev.stopped
              AND d.slot=54 AND d.checksum=sha256(d.content)
              AND pins#>>'{third,inventory}'=encode(sha256(convert_to(
                  '54/'||encode(d.checksum,'hex'),'UTF8')),'hex')
            UNION ALL
            SELECT e.position,e.content,5 FROM gmi.evaluation_entries e
            WHERE e.ticket=(pins#>>'{third,ticket}')::uuid
              AND e.kind='response' AND e.position=3 AND e.seq=5
              AND e.head=pins#>>'{third,head}' AND e.checksum=pins#>>'{third,response}'
              AND e.checksum=encode(sha256(e.content),'hex') AND e.checksum=e.evidence
        ) saved
        WHERE pins#>>'{third,root}'=p_proof ORDER BY saved.grp,saved.slot;
        GET DIAGNOSTICS found_count=ROW_COUNT;
        IF found_count<>9 OR p_until<=clock_timestamp()
           OR gmi.evaluation_fence(p_owner,p_task,p_bound,p_agent,p_epoch,
               p_token,p_head) IS DISTINCT FROM true OR p_until<=clock_timestamp()
        THEN RAISE EXCEPTION 'Incomplete sealed draft use'; END IF;
        RETURN;
    END IF;
"""


def reader(sql: str) -> str:
    start = "    IF root AND EXISTS ("
    return replace_once(sql, start, _REPLAY + start)
