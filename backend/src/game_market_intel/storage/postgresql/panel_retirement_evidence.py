"""SC173. Witness the withdrawn review without reading the answers.

All values are bound to the signed maintenance plan outside this module.
The previous journals and the stopped operation are checked again under lock.
"""

from game_market_intel.storage.postgresql.evaluation_panel_start import _SESSION

STORAGE = """
SET LOCAL ROLE gmi_schema_owner;
SET LOCAL timezone='UTC';
SET LOCAL DateStyle='ISO, MDY';
SET LOCAL search_path=pg_catalog;
ALTER TABLE gmi.evaluation_panel_isolations
    DROP CONSTRAINT evaluation_panel_isolations_singleton_check,
    ADD CONSTRAINT evaluation_panel_isolations_singleton_check
        CHECK (singleton BETWEEN 1 AND 6);
ALTER TABLE gmi.evaluation_panel_assessments
    DROP CONSTRAINT evaluation_panel_assessments_singleton_check,
    ADD CONSTRAINT evaluation_panel_assessments_singleton_check
        CHECK (singleton BETWEEN 1 AND 6);
SELECT set_config('gmi.six_schema_xid',pg_current_xact_id()::text,true) IS NOT NULL;
RESET ROLE;
"""

BIND = """
SELECT set_config('gmi.six_owner',CAST(:owner AS text),true) IS NOT NULL
      ,set_config('gmi.six_row',CAST(:sixth AS text),true) IS NOT NULL
      ,set_config('gmi.six_books',CAST(:books AS text),true) IS NOT NULL
      ,set_config('gmi.six_history',CAST(:history AS text),true) IS NOT NULL
      ,set_config('gmi.six_isolation',CAST(:isolation AS text),true) IS NOT NULL
      ,set_config('gmi.six_decision',CAST(:decision AS text),true) IS NOT NULL
      ,set_config('gmi.six_until',CAST(:until_utc AS text),true) IS NOT NULL
"""

# Both audit tables are immutable SC172 metadata only. No ballot, packet,
# account credential, failure identifier or diagnostic ciphertext participates.
HISTORY = """
SELECT encode(sha256(convert_to(jsonb_agg(
           jsonb_build_array(to_jsonb(i),to_jsonb(a)) ORDER BY i.singleton
       )::text,'UTF8')),'hex')
FROM gmi.evaluation_panel_isolations i
JOIN gmi.evaluation_panel_assessments a USING(singleton,operation,owner_id,account_day)
WHERE i.singleton BETWEEN 1 AND 5
"""

# Exact metadata projection. Verify inherited skip links via their journal
# checksums and independently attested pins. Do not reopen original votes.
SIXTH = f"""
SELECT p.study,t.ticket,h.operation,c.contact,sent.head,h.account_day,c.checked,
       p.withdrawn,d.balances,d.prior,
       (r.budget->'items'->(v.slot-1))=to_jsonb(unit) AS slot_bound,
       (p.day_receipt IS NOT DISTINCT FROM r.day_receipt
        AND ((p.day_receipt IS NULL AND m.budget->'daily'='null'::jsonb)
          OR (p.day_receipt IS NOT NULL
            AND m.budget#>>'{{daily,version}}'='controlled-day-v1'
            AND m.budget#>>'{{daily,receipt}}'=p.day_receipt
            AND CASE WHEN jsonb_typeof(m.budget#>'{{daily,nano}}')='number'
                     AND m.budget#>>'{{daily,nano}}' ~ '^[1-9][0-9]{{0,15}}$'
                THEN (m.budget#>>'{{daily,nano}}')::bigint<=9000000000000000
                ELSE false END
            AND p.day_receipt NOT IN (p.scope,r.approval)))
        AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks rc
            WHERE rc.ticket=t.ticket
              AND rc.day_receipt IS DISTINCT FROM p.day_receipt)) AS day_bound,
       jsonb_build_array(p.study,t.ticket,h.operation,c.contact,h.account_day,
            p.seal,t.binding,v.pin,v.request,sent.head,g.release,g.approval,
            g.protocol_hash,g.history_pin,g.projection_pin,g.ledger_pin,
            g.old_study,g.old_task,g.research_paid,
            (SELECT jsonb_agg(s.pin ORDER BY s.position)
             FROM gmi.evaluation_positions s
             WHERE s.ticket=t.ticket AND s.position BETWEEN 1 AND 3),
            (SELECT jsonb_agg(s.operation ORDER BY s.position)
             FROM gmi.evaluation_positions s
             WHERE s.ticket=t.ticket AND s.position BETWEEN 1 AND 3),
            to_char(c.checked AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
            to_char(p.withdrawn AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
       ) AS manifest
INTO STRICT ev
FROM gmi.evaluation_panel_r2 g
JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id
 AND p.seal=g.seal AND p.deadline=g.deadline
JOIN gmi.evaluation_mandates m ON m.study=p.study AND m.seal=p.seal
 AND m.owner_id=p.owner_id AND m.trial_id=p.trial_id AND m.deadline=p.deadline
 AND m.scope=p.scope
JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.owner_id=p.owner_id
 AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn AND r.deadline=p.deadline
 AND r.budget=m.budget AND r.approval=g.approval AND cardinality(r.samples)=2
 AND r.samples[1]<>r.samples[2] AND r.review=36*unit
 AND (r.budget->'items'->>23)::bigint=unit
JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
 AND stop.decided=p.withdrawn AND p.withdrawn<=clock_timestamp()
JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket AND t.study=g.study AND t.lane=0
 AND t.stopped=p.withdrawn AND t.opens>=r.opens AND t.deadline<=r.deadline
JOIN gmi.evaluation_decisions permit ON permit.study=g.study
 AND permit.lane=0 AND permit.decided<=t.opens
JOIN gmi.evaluation_panel_preview pv ON pv.singleton=7 AND pv.owner_id=u
 AND pv.ledger_pin=g.ledger_pin AND pv.release=g.release AND pv.born<=r.opens
 AND pv.ticket NOT IN (g.study,g.ticket) AND pv.study NOT IN (g.study,g.ticket)
 AND pv.seal<>g.seal AND pv.history_pin<>g.history_pin
 AND pv.projection_pin<>g.projection_pin
JOIN gmi.evaluation_panel_isolations root ON root.singleton=1
 AND root.owner_id=u AND root.study=g.old_study AND root.ticket=g.old_task
JOIN gmi.evaluation_plans origin ON origin.study=root.study AND origin.owner_id=u
 AND origin.trial_id=p.trial_id AND origin.seal=root.seal
JOIN gmi.evaluation_panel_isolations previous ON previous.singleton=5
 AND previous.owner_id=u AND previous.seal=pv.old_seal
 AND previous.decision_pin=pv.decision AND previous.isolated_at<=pv.born
JOIN gmi.evaluation_panel_r2 old ON old.singleton=10 AND old.owner_id=u
 AND old.study=previous.study AND old.ticket=previous.ticket AND old.seal=previous.seal
 AND old.protocol_hash=g.protocol_hash AND old.ledger_pin=g.ledger_pin
 AND old.old_study=root.study AND old.old_task=root.ticket
 AND old.research_paid=g.research_paid
JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.position=4
 AND v.slot=27 AND v.sample=r.samples[1] AND v.request IS NOT NULL
JOIN gmi.evaluation_holds h ON h.operation=v.operation AND h.issued>=t.opens
 AND h.dispatched IS NOT NULL AND h.response_id IS NULL
 AND h.account_day=(h.issued AT TIME ZONE 'UTC')::date
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
 AND q.owner_user_id=u AND q.session_id=h.reserved_session AND q.state='cancelled'
 AND q.finished_at=p.withdrawn AND q.deadline=t.deadline
JOIN gmi.evaluation_entries a ON a.ticket=t.ticket AND a.seq=1
 AND a.kind='panel' AND a.position=0 AND a.prior=t.binding
 AND a.evidence=t.binding AND a.recorded>=t.opens
JOIN gmi.evaluation_panel_starts accepted ON accepted.ticket=t.ticket
 AND accepted.binding=t.binding AND accepted.checkpoint=a.head
 AND accepted.protocol_hash=g.protocol_hash AND accepted.history_pin=g.history_pin
 AND accepted.accepted BETWEEN a.recorded AND h.issued
 AND accepted.auth_until=least(accepted.idle_deadline,t.deadline,g.deadline)
JOIN gmi.evaluation_panel_intents launch ON launch.ticket=t.ticket
 AND launch.binding=t.binding AND launch.session_pin=accepted.session_pin
 AND accepted.session_pin={_SESSION}
 AND launch.session_deadline=accepted.session_deadline
 AND launch.requested BETWEEN t.opens AND a.recorded
 AND launch.auth_until=least(g.deadline,t.deadline,launch.idle_deadline)
 AND accepted.idle_deadline<=launch.auth_until
 AND accepted.generation IN (1,2) AND a.generation<=accepted.generation
 AND (a.generation<accepted.generation OR accepted.worker=a.worker)
JOIN gmi.evaluation_entries tail ON tail.ticket=t.ticket AND tail.seq=4
 AND tail.position=3 AND tail.kind='skip'
JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=5
 AND req.kind='request' AND req.position=4 AND req.prior=tail.head
 AND req.checksum=v.request AND req.evidence=v.pin
 AND req.recorded BETWEEN tail.recorded AND h.issued
JOIN gmi.evaluation_entries sent ON sent.ticket=t.ticket AND sent.seq=6
 AND sent.kind='dispatch' AND sent.position=4 AND sent.prior=req.head
 AND sent.evidence=v.pin AND sent.recorded>=h.dispatched
 AND sent.checksum=encode(sha256(uuid_send(h.operation)||decode(v.request,'hex')),'hex')
 AND sent.head=gmi.evaluation_tip(t.ticket)
JOIN gmi.evaluation_contacts c ON c.operation=h.operation AND c.ordinal=0
 AND c.head=sent.head AND c.worker=sent.worker AND c.generation=sent.generation
 AND c.issued>=sent.recorded AND c.checked IS NOT NULL AND c.checked<=p.withdrawn
 AND (c.checked AT TIME ZONE 'UTC')::date=h.account_day
 AND c.checked+interval '30 seconds'<=least(t.deadline,accepted.auth_until,
                                           h.dispatched+interval '240 seconds')
 AND least(t.deadline,h.dispatched+interval '240 seconds')<=clock_timestamp()
 AND c.transition_xid<>h.transition_xid AND c.received IS NULL
 AND c.status IS NULL AND c.fingerprint IS NULL
JOIN gmi.evaluation_leases l ON l.ticket=t.ticket AND l.worker=c.worker
 AND l.fence=c.generation AND l.until_at>c.checked AND l.until_at<=clock_timestamp()
 AND (l.fence>accepted.generation OR
     (l.fence=accepted.generation AND l.worker=accepted.worker))
JOIN gmi.evaluation_panel_relay relay ON relay.singleton=7 AND relay.ticket=t.ticket
 AND relay.operation=h.operation AND relay.contact=c.contact
 AND relay.queued IS NOT NULL AND relay.cleared<=clock_timestamp()
 AND relay.opaque IS NULL
JOIN gmi.evaluation_postings d ON d.operation=h.operation AND d.reason='reserve'
 AND d.account_day=h.account_day AND d.held_change=unit AND d.spent_change=0
JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
 AND admit.reason='admit' AND admit.exposure=r.review
 AND admit.checked BETWEEN t.opens AND h.issued
WHERE g.singleton=11 AND g.owner_id=u AND h.operation=op
 AND g.xmin<>pg_current_xact_id()::xid AND stop.xmin<>pg_current_xact_id()::xid
 AND launch.issued_tx<>pg_current_xact_id() AND c.transition_xid<>pg_current_xact_id()
 AND h.transition_xid<>pg_current_xact_id()
 AND (SELECT count(*) FROM gmi.evaluation_tickets prior
      WHERE prior.study=p.study AND prior.lane IN (1,2) AND prior.stopped<=t.opens)=2
 AND (SELECT count(*) FROM gmi.evaluation_positions v2 WHERE v2.ticket=t.ticket)=4
 AND (SELECT count(*)=6 AND bool_and(j.head=encode(sha256(convert_to(
        'paired-entry-v1/'||j.ticket||'/'||j.seq||'/'||j.prior||'/'||j.kind||'/'||
        j.position||'/'||j.evidence||'/'||j.checksum||'/'||j.worker||'/'||
        j.generation,'UTF8')),'hex'))
      FROM gmi.evaluation_entries j WHERE j.ticket=t.ticket)
 AND (SELECT count(*) FROM gmi.evaluation_positions s
      JOIN gmi.evaluation_results x USING(operation)
      JOIN gmi.evaluation_entries e ON e.ticket=s.ticket AND e.seq=s.position+1
       AND e.kind='skip' AND e.position=s.position AND e.evidence=s.pin
       AND e.checksum=encode(sha256(convert_to(s.pin,'UTF8')),'hex')
      JOIN gmi.evaluation_entries pred ON pred.ticket=s.ticket
       AND pred.seq=s.position AND pred.head=e.prior
      WHERE s.ticket=t.ticket AND s.position BETWEEN 1 AND 3
       AND s.sample=r.samples[1] AND s.slot=23+s.position AND s.request IS NULL
       AND x.state='skipped' AND x.consumed=0 AND x.evidence=s.pin
       AND e.recorded BETWEEN accepted.accepted AND x.recorded
       AND x.recorded<=req.recorded
       AND NOT EXISTS(SELECT FROM gmi.evaluation_holds hh
                      WHERE hh.operation=s.operation)
       AND NOT EXISTS(SELECT FROM gmi.evaluation_contacts cc
                      WHERE cc.operation=s.operation)
       AND NOT EXISTS(SELECT FROM gmi.evaluation_postings pp
                      WHERE pp.operation=s.operation)
       AND NOT EXISTS(SELECT FROM gmi.evaluation_risk_checks kk
                      WHERE kk.operation=s.operation))=3
 AND EXISTS(SELECT FROM gmi.evaluation_risk_checks risk
      WHERE risk.operation=h.operation
         OR (risk.ticket=t.ticket AND risk.reason<>'admit')
      HAVING array_agg(risk.reason ORDER BY risk.reason)
          =ARRAY['confirm','dispatch','reserve']
      AND bool_and((risk.operation=h.operation AND risk.ticket=t.ticket
       AND risk.exposure=unit AND risk.balances=d.balances
       AND risk.checked BETWEEN h.issued AND p.withdrawn
       AND CASE risk.reason WHEN 'reserve' THEN risk.checked<=h.dispatched
          WHEN 'dispatch' THEN risk.checked BETWEEN h.dispatched AND sent.recorded
          WHEN 'confirm' THEN risk.checked BETWEEN c.issued AND c.checked END) IS TRUE))
FOR UPDATE OF p,r,t,h,c,l,relay;
"""
