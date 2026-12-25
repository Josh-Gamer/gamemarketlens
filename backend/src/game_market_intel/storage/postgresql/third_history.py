"""SC160. Bind the second lane's third paid answer to its original ticket.

The earlier two remain on the SC152 ticket. This is a metadata proof, not
an inventory endorsement, a new supplier permit or a new money operation.
"""

import re

from game_market_intel.storage.postgresql import seal_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The strategy endorsement and separate readback had to finish within 180s.
# Only the checkpoint had 240s, on the same clock. It closed the source
# window before the model operation, long before withdrawal of the ticket.
_SEALED = """
    AND link160.seal_ready_at>=endorsement160.approved
    AND link160.seal_ready_at<strategy160.checked+interval '180 seconds'
    AND link160.seal_ready_tx<>endorsement160.accepted_tx
    AND link160.seal_ready_tx<>strategy160.issued_tx
    AND win160.stopped_at>=link160.seal_ready_at
JOIN gmi.evaluation_entries mark160 ON mark160.ticket=second160.ticket
    AND mark160.seq=2 AND mark160.kind='strategy' AND mark160.position=2
    AND mark160.prior=root160.head AND mark160.evidence=strategy160.proof
    AND mark160.recorded>=win160.stopped_at AND mark160.recorded<second160.deadline
    AND mark160.recorded<strategy160.checked+interval '240 seconds'
    AND mark160.content=convert_to(mark160.evidence,'UTF8')
    AND mark160.checksum=encode(sha256(mark160.content),'hex')
"""

_PAID = """
JOIN gmi.evaluation_positions op160 ON op160.ticket=second160.ticket
    AND op160.sample=win160.sample AND op160.position=3 AND op160.slot=3
JOIN gmi.evaluation_entries req160 ON req160.ticket=op160.ticket
    AND req160.seq=3 AND req160.kind='request' AND req160.position=3
    AND req160.prior=mark160.head AND req160.evidence=op160.pin
    AND req160.checksum=op160.request AND req160.recorded>=mark160.recorded
JOIN gmi.evaluation_holds hold160 ON hold160.operation=op160.operation
    AND hold160.issued>=req160.recorded AND hold160.reserved_session=job160.session_id
    AND hold160.account_day=(hold160.dispatched AT TIME ZONE 'UTC')::date
    AND hold160.response_id IS NOT NULL
JOIN gmi.evaluation_entries sent160 ON sent160.ticket=op160.ticket
    AND sent160.seq=4 AND sent160.kind='dispatch' AND sent160.position=3
    AND sent160.prior=req160.head AND sent160.evidence=op160.pin
    AND sent160.recorded>=hold160.dispatched AND sent160.checksum=encode(
        sha256(uuid_send(op160.operation)||decode(op160.request,'hex')),'hex')
JOIN gmi.evaluation_results result160 ON result160.operation=op160.operation
    AND result160.state='answered' AND result160.consumed>0
    AND result160.bill IS NOT NULL
JOIN gmi.evaluation_entries ans160 ON ans160.ticket=op160.ticket
    AND ans160.seq=5 AND ans160.kind='response' AND ans160.position=3
    AND ans160.prior=sent160.head AND ans160.checksum=result160.evidence
    AND ans160.evidence=result160.evidence AND ans160.recorded<second160.deadline
    AND ans160.recorded<=second160.stopped AND result160.recorded<=ans160.recorded
JOIN gmi.evaluation_postings debit160 ON debit160.operation=op160.operation
    AND debit160.reason='reserve' AND debit160.account_day=hold160.account_day
    AND debit160.spent_change=0 AND debit160.held_change>=result160.consumed
    AND debit160.held_change=(roster160.budget#>>'{items,2}')::bigint
JOIN gmi.evaluation_postings paid160 ON paid160.operation=op160.operation
    AND paid160.reason='settle' AND paid160.account_day=hold160.account_day
    AND paid160.held_change=-debit160.held_change
    AND paid160.spent_change=result160.consumed
"""

# Confirm creation once and require a contiguous, fully acknowledged series
# ending in exactly one completion. Later status polls may use a fresh lease.
_ACCOUNTING = """
    AND EXISTS (
        SELECT FROM gmi.evaluation_contacts c WHERE c.operation=op160.operation
        HAVING min(c.ordinal)=0 AND count(*)=max(c.ordinal)+1
          AND count(*) FILTER (WHERE c.status='completed')=1
          AND (array_agg(c.status ORDER BY c.ordinal DESC))[1]='completed'
          AND bool_and((c.head=sent160.head AND c.issued>=sent160.recorded
              AND c.checked>=c.issued
              AND c.received BETWEEN c.checked AND result160.recorded
              AND c.status IN ('queued','in_progress','completed')
              AND c.fingerprint IS NOT NULL AND (c.ordinal>0 OR
                   (c.worker=sent160.worker
                    AND c.generation=sent160.generation))) IS TRUE))
    AND EXISTS (
        SELECT FROM gmi.evaluation_risk_checks r
        WHERE r.operation=op160.operation
        HAVING count(*)=3 AND bool_and((r.ticket=second160.ticket
            AND r.reason IN ('reserve','dispatch','confirm')
            AND r.exposure=debit160.held_change
            AND r.checked BETWEEN hold160.issued AND result160.recorded) IS TRUE))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_postings x
        WHERE x.operation=op160.operation AND x.reason='release')
    AND NOT EXISTS (
        SELECT FROM gmi.evaluation_postings x CROSS JOIN generate_series(0,2) AS book(i)
        WHERE x.operation=op160.operation AND (
            x.balances->i IS DISTINCT FROM
            (jsonb_build_array((x.prior->i->>0)::bigint+x.held_change,
                (x.prior->i->>1)::bigint+x.spent_change,(x.prior->i->>2)::bigint)
            || CASE WHEN i=2 THEN '[]'::jsonb ELSE jsonb_build_array(
                (x.prior->i->>3)::bigint
                    +CASE WHEN x.reason='reserve' THEN 1 ELSE -1 END)
               END)))
"""

# The independent reader recomputes the full canonical Record digest. The
# signed registration binds that digest and the separately granted new use.
_PIN = """
    AND third160.item=jsonb_build_object('version','settled-comparison-v1',
        'prior_seal',plan160.seal,'ticket',second160.ticket,'sample',win160.sample,
        'operation',op160.operation,'head',ans160.head,'root',root160.evidence,
        'root_head',root160.head,'strategy_proof',strategy160.proof,
        'request',req160.checksum,'response',ans160.checksum,
        'response_hash',encode(sha256(convert_to(hold160.response_id,'UTF8')),'hex'),
        'consumed',result160.consumed,'scope',strategy160.scope,
        'receipt',strategy160.receipt,'inventory',strategy160.inventory,
        'review',strategy160.review,'checked',third160.item->>'checked',
        'approved',third160.item->>'approved','completed',third160.item->>'completed',
        'ledger',third160.item->>'ledger','authority',third160.item->>'authority')
    AND third160.item->>'checked' ~ '(Z|[+]00:00)$'
    AND third160.item->>'approved' ~ '(Z|[+]00:00)$'
    AND third160.item->>'completed' ~ '(Z|[+]00:00)$'
    AND (third160.item->>'checked')::timestamptz=strategy160.checked
    AND (third160.item->>'approved')::timestamptz=endorsement160.approved
    AND (third160.item->>'completed')::timestamptz=ans160.recorded
    AND endorsement160.approved<ans160.recorded
    AND strategy160.checked>(replacement.pins#>>'{comparison,completed}')::timestamptz
    AND (SELECT count(DISTINCT h) FROM unnest(ARRAY[
          third160.item->>'authority',third160.item->>'ledger',
          plan160.seal,ans160.head,root160.evidence,root160.head,strategy160.proof,
          strategy160.scope,strategy160.review,strategy160.receipt,
          strategy160.inventory,
          req160.checksum,ans160.checksum,third160.item->>'response_hash'
        ]) AS hashes(h) WHERE h ~ '^[0-9a-f]{64}$' AND h<>repeat('0',64))=14
    AND third160.item->>'authority'<>replacement.pins#>>'{comparison,authority}'
    AND third160.item->>'authority'<>original160.pins#>>'{comparison,authority}'
    AND third160.item->>'ledger'<>replacement.pins#>>'{comparison,ledger}'
"""


def _aliases(sql: str) -> str:
    """Only rename the relations in the frozen terminal witness."""
    return re.sub(r"\b([a-z]+)159\b", r"\g<1>160", sql)


def _closed() -> str:
    """Keep both source bindings and all exclusions except the five entries."""
    sql = replace_once(
        _aliases(seal_history.CLOSED),
        "link160.operator_retry AND NOT link160.seal_retry",
        "link160.seal_retry AND NOT "
        "coalesce((to_jsonb(link160)->>'third_retry')::boolean,false)",
    )
    sql = replace_once(
        sql,
        "win160.stopped_at=second160.stopped",
        "win160.opens=second160.opens",
    )
    sql = replace_once(
        sql,
        "    AND strategy160.checked+interval '180 seconds'<=plan160.withdrawn\n",
        "",
    )
    deadline = "    AND second160.deadline<=plan160.deadline"
    sql = replace_once(sql, deadline, deadline + _SEALED.rstrip())
    sql = replace_once(
        sql,
        "WHERE plan160.seal=replacement.pins->>'seal_retry'",
        _PAID
        + """JOIN gmi.evaluation_plans earlier160
    ON earlier160.seal=original160.pins->>'seal_retry'
    AND earlier160.owner_id=plan160.owner_id AND earlier160.trial_id=plan160.trial_id
    AND earlier160.withdrawn<=roster160.opens
JOIN gmi.evaluation_decisions allow160 ON allow160.study=plan160.study
    AND allow160.lane=2
    AND allow160.decided BETWEEN first160.stopped AND second160.opens
CROSS JOIN LATERAL (SELECT replacement.pins->'third' item) third160
WHERE plan160.seal=replacement.pins#>>'{third,prior_seal}'
    AND oldpage160.page->>'version'='paired-continuation-v1'
    AND oldpage160.page->'budget'=roster160.budget
    AND oldpage160.page#>>'{targets,1,sample}'=win160.sample::text
    AND oldpage160.page#>>'{targets,0,sample}'=dormant160.sample::text
    AND first160.opens=roster160.opens AND first160.opens=dormant160.opens
    AND first160.deadline=dormant160.deadline AND first160.stopped>=first160.opens
    AND job160.deadline=second160.deadline AND ans160.recorded<replacement.opens
    AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations x
        WHERE x.ticket IN (first160.ticket,second160.ticket))""",
    )
    sql = replace_once(
        sql, "replacement.pins ? 'operator_retry'", "replacement.pins ? 'seal_retry'"
    )
    sql = replace_once(
        sql, "replacement.pins-'seal_retry'", "replacement.pins-'third'"
    )
    sql = replace_once(
        sql,
        "WHERE x.ticket IN (first160.ticket,second160.ticket)\n"
        "            OR x.sample=ANY(roster160.samples))\n"
        "    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries",
        "WHERE (x.ticket IN (first160.ticket,second160.ticket)\n"
        "            OR x.sample=ANY(roster160.samples))\n"
        "            AND x.operation<>op160.operation)\n"
        "    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries",
    )
    sql = replace_once(
        sql,
        "x.ticket=second160.ticket AND x.seq<>1",
        """x.ticket=second160.ticket AND (
            x.seq>5 OR x.head<>encode(sha256(convert_to('paired-entry-v1/'||x.ticket
              ||'/'||x.seq||'/'||x.prior||'/'||x.kind||'/'||x.position||'/'||x.evidence
              ||'/'||x.checksum||'/'||coalesce(x.worker::text,'-')||'/'
              ||coalesce(x.generation::text,'-'),'UTF8')),'hex'))""",
    )
    return sql + _ACCOUNTING + _PIN


CLOSED = _closed()


def _history() -> str:
    """Present each prior gate with exactly the fields that existed at its seal."""
    sql = seal_history.HISTORY
    for keys in (
        "'citation_retry','dispatch_retry','registered_retry','operator_retry'",
        "'dispatch_retry','registered_retry','operator_retry'",
        "'registered_retry','operator_retry'",
        "'operator_retry'",
    ):
        sql = replace_once(
            sql,
            f"-ARRAY[{keys},'seal_retry']",
            f"-ARRAY[{keys},'seal_retry','third']",
        )
    sql = replace_once(
        sql,
        "SELECT (fresh#>'{continuation,lookup_retry}')-'seal_retry' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')"
        "-ARRAY['seal_retry','third'] pins,",
    )
    sql = replace_once(
        sql,
        "SELECT fresh#>'{continuation,lookup_retry}' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')-'third' pins,",
    )
    previous = (
        "AND (used.seal_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE))"
    )
    sql = replace_once(
        sql,
        previous + ")",
        previous + " AND (used.third_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'third') IS TRUE)))",
    )
    gate = (
        "    AND (NOT ((fresh#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE)"
    )
    _, tail = seal_history.HISTORY.split(gate)
    # Only the third debit is new relative to SC159. The SC152 gate already
    # charges the first two to the original ticket. No phase or total reset.
    tail = _aliases(replace_once(tail, seal_history.CLOSED, CLOSED))
    tail = replace_once(
        tail,
        "roster160.samples,oldpage160.page",
        "roster160.samples,oldpage160.page,roster160.budget,result160.consumed",
    )
    binding = "AND prior160.third_op=completed.third_op"
    tail = replace_once(
        tail,
        binding,
        binding
        + """
          AND (next_roster.budget->>'research')::bigint+prior160.consumed
              <=(prior160.budget->>'research')::bigint
          AND (next_roster.budget->>'total')::bigint+prior160.consumed
              <=(prior160.budget->>'total')::bigint
          AND (fresh#>>'{continuation,lookup_retry,comparison,consumed}')::bigint
              +prior160.consumed<=(next_roster.budget#>>'{phases,0}')::bigint""",
    )
    return sql + replace_once(gate, "'seal_retry'", "'third'") + tail


HISTORY = _history()
HISTORY_QUERY = replace_once(seal_history.HISTORY_QUERY, seal_history.HISTORY, HISTORY)
