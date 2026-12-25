"""Restrict the frozen comparison to its original sealed graph and new-use grants."""

from game_market_intel.storage.postgresql import third_reference_sql
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The old approval remains on its own ticket. Only the new use, subject
# coordinates, validity and individual grants change. Never copy an old grant.
_ENDORSE = """
    ELSIF t.lane=2 AND EXISTS (
        SELECT FROM gmi.evaluation_packets k WHERE k.study=p_study
          AND convert_from(k.packet,'UTF8')::jsonb ? 'frozen')
    THEN
        IF NOT EXISTS (
            SELECT FROM gmi.evaluation_packets k
            CROSS JOIN LATERAL (
                SELECT convert_from(k.packet,'UTF8')::jsonb->'frozen' pin OFFSET 0
            ) active
            JOIN gmi.evaluation_attestations prev
                ON prev.ticket=(active.pin->>'ticket')::uuid
                AND prev.pin=active.pin->>'signature'
                AND prev.proof=active.pin->>'inventory'
                AND prev.request<>p_request AND prev.approved<born
            CROSS JOIN LATERAL (
                SELECT convert_from(prev.document,'UTF8')::jsonb old_receipt OFFSET 0
            ) historic
            JOIN gmi.evaluation_rosters roster ON roster.study=k.study
            WHERE k.study=p_study AND prev.pin=v->>'inherited_from'
              AND encode(sha256(k.packet),'hex')=p_seal
              AND old_receipt->>'registration'=active.pin->>'seal'
              AND old_receipt->>'root'=v->>'root'
              AND old_receipt#>'{review,links}'=v#>'{review,links}'
              AND old_receipt#>'{review,policy}'=v#>'{review,policy}'
              AND (old_receipt->'schedule')-ARRAY['decision','items']
                  =(v->'schedule')-ARRAY['decision','items']
              AND old_receipt#>>'{schedule,decision}'<>v#>>'{schedule,decision}'
              AND jsonb_array_length(old_receipt#>'{schedule,items}')>0
              AND NOT EXISTS (
                  SELECT FROM jsonb_array_elements(old_receipt#>'{schedule,items}')
                      WITH ORDINALITY earlier(obj,num)
                  FULL JOIN jsonb_array_elements(v#>'{schedule,items}')
                      WITH ORDINALITY later(obj,num) USING(num)
                  WHERE (earlier.obj-ARRAY['permission','until']
                            =later.obj-ARRAY['permission','until']
                      AND earlier.obj->>'permission'<>later.obj->>'permission'
                      AND (later.obj->>'until')::timestamptz>roster.deadline)
                        IS NOT TRUE)
        ) THEN RAISE EXCEPTION 'Missing equivalent frozen approval'; END IF;
        stamp:=clock_timestamp();
        IF stamp>=t.deadline OR NOT EXISTS (
            SELECT FROM gmi.evaluation_leases l WHERE l.ticket=p_task
              AND l.fence>=2 AND l.until_at>clock_timestamp())
        THEN RAISE EXCEPTION 'Expired frozen comparison lease'; END IF;
"""


def endorse(sql: str) -> str:
    marker = "    ELSIF v ? 'inherited_from' THEN"
    return replace_once(sql, marker, _ENDORSE + marker)


_CHECK = """
    IF t.lane=2 AND tag IN ('inventory','inputs') AND EXISTS (
        SELECT FROM gmi.evaluation_packets k WHERE k.study=t.study
          AND convert_from(k.packet,'UTF8')::jsonb ? 'frozen')
    THEN
        IF cnt<>3 OR NOT EXISTS (
            SELECT FROM gmi.evaluation_packets k
            CROSS JOIN LATERAL (
                SELECT convert_from(k.packet,'UTF8')::jsonb->'frozen' pin OFFSET 0
            ) active
            JOIN gmi.evaluation_attestations a ON a.ticket=task
                AND convert_from(a.document,'UTF8')::jsonb->>'inherited_from'
                    =active.pin->>'signature'
            JOIN gmi.evaluation_entries parent
                ON parent.ticket=(active.pin->>'ticket')::uuid
                AND parent.kind=tag
                AND parent.seq=CASE tag WHEN 'inventory' THEN 3 ELSE 16 END
                AND parent.checksum=encode(sha256(parent.content),'hex')
            CROSS JOIN LATERAL (
                SELECT convert_from(parent.content,'UTF8')::jsonb src,
                    convert_from(payload,'UTF8')::jsonb dst OFFSET 0
            ) documents
            WHERE k.study=t.study AND (
                (tag='inventory' AND parent.evidence=active.pin->>'inventory'
                  AND expected=a.prior AND src-'prior'=dst-'prior'
                  AND (src->'prior')-ARRAY['batch','at','deadline','evidence']
                      =(dst->'prior')-ARRAY['batch','at','deadline','evidence']
                  AND dst#>>'{prior,batch}'
                      =convert_from(k.packet,'UTF8')::jsonb->>'scope'
                  AND (dst#>>'{prior,deadline}')::timestamptz=r.deadline
                  AND NOT EXISTS (
                      SELECT FROM jsonb_array_elements(src#>'{prior,evidence}')
                          WITH ORDINALITY old_item(obj,i)
                      FULL JOIN jsonb_array_elements(dst#>'{prior,evidence}')
                          WITH ORDINALITY new_item(obj,i) USING(i)
                      WHERE (old_item.obj-ARRAY['license_sha256','valid_until']
                               =new_item.obj-ARRAY['license_sha256','valid_until']
                          AND old_item.obj->>'license_sha256'
                              <>new_item.obj->>'license_sha256'
                          AND (new_item.obj->>'valid_until')::timestamptz>r.deadline
                          AND new_item.obj->>'license_sha256'
                              =convert_from(a.document,'UTF8')
                              ::jsonb#>'{schedule,items}'->(old_item.i-1)::int
                                  ->>'permission'
                          AND (new_item.obj->>'valid_until')::timestamptz
                              =(convert_from(a.document,'UTF8')::jsonb
                                  #>'{schedule,items}'->(old_item.i-1)::int
                                  ->>'until')::timestamptz
                      ) IS NOT TRUE))
                OR (tag='inputs' AND parent.evidence=active.pin->>'inputs'
                  AND parent.checksum=active.pin->>'checksum'
                  AND EXISTS (SELECT FROM gmi.evaluation_entries e
                      WHERE e.ticket=task AND e.seq=3 AND e.kind='inventory'
                        AND e.head=expected AND e.prior=a.prior AND e.evidence=a.proof
                        AND e.checksum=a.checksum AND e.xmin<>pg_current_xact_id()::xid)
                  AND src-ARRAY['lineage','spec']=dst-ARRAY['lineage','spec']
                  AND (src->'spec')-ARRAY['study','sample']
                      =(dst->'spec')-ARRAY['study','sample']
                  AND src#>>'{spec,study}'=active.pin->>'study'
                  AND src#>>'{spec,sample}'=active.pin->>'sample'
                  AND dst#>>'{spec,study}'=t.study::text
                  AND dst#>>'{spec,sample}'=target_id::text
                  AND dst->>'lineage' ~ '^[a-f0-9]{64}$'
                  AND dst->>'lineage'<>src->>'lineage')))
        THEN RAISE EXCEPTION 'Changed frozen comparison'; END IF;
        IF tag='inputs' THEN cnt:=7; END IF;
    END IF;
"""


def checkpoint(sql: str) -> str:
    marker = "IF required IS NULL OR cnt<>required"
    return replace_once(sql, marker, _CHECK + marker)


_INPUT = """
            UNION ALL
            SELECT e.position,e.content,6 FROM gmi.evaluation_entries e
            JOIN gmi.evaluation_attestations a ON a.ticket=p_task
            JOIN gmi.evaluation_entries j ON j.ticket=p_task AND j.head=p_head
                AND j.kind='inventory' AND j.position=3 AND j.seq=3
                AND j.prior=a.prior AND j.evidence=a.proof AND j.checksum=a.checksum
                AND j.xmin::text::bigint IS DISTINCT FROM
                    mod(pg_current_xact_id_if_assigned()::text::numeric,4294967296)
            WHERE e.ticket=(frozen->>'ticket')::uuid AND e.seq=16 AND e.kind='inputs'
              AND e.position=7 AND e.evidence=frozen->>'inputs'
              AND e.checksum=frozen->>'checksum'
              AND e.checksum=encode(sha256(e.content),'hex')
              AND convert_from(a.document,'UTF8')::jsonb->>'inherited_from'
                  =frozen->>'signature'
"""


def reader(sql: str) -> str:
    # Only the fenced third checkpoint can consume the old input. All later
    # steps read their own newly committed input with the original checksum.
    fragment = third_reference_sql._REPLAY
    extra = replace_once(
        fragment,
        "'{continuation,lookup_retry}' pins",
        "'{continuation,lookup_retry}' pins,"
        "convert_from(k.packet,'UTF8')::jsonb->'frozen' frozen",
    )
    marker = "        ) saved"
    extra = replace_once(extra, marker, _INPUT + marker)
    extra = replace_once(
        extra,
        "IF found_count<>9 OR",
        """IF found_count<>(CASE WHEN EXISTS (
            SELECT FROM gmi.evaluation_packets k JOIN gmi.evaluation_entries e
                ON e.ticket=p_task AND e.head=p_head AND e.kind='inventory'
            WHERE k.study=p_study AND convert_from(k.packet,'UTF8')::jsonb ? 'frozen')
            THEN 10 ELSE 9 END) OR""",
    )
    return replace_once(sql, fragment, extra)
