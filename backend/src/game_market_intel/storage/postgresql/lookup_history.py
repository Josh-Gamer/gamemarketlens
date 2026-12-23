"""SC150. Identify a single unobserved ITAD lookup on a closed second lane.

Only the signed successor can name the old occupancy. The caller verifies
the independent decision, the inventory digest and current authority.
This predicate never issues a permit or removes an unknown from the ledger.
"""

import re

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def idle_guard(original: str) -> str:
    """SC150 alone may migrate past one closed lookup, never settle it."""
    guard = replace_once(
        replace_once(
            original, "c.sample,c.slot,c.issued", "w.study,c.sample,c.slot,c.issued"
        ),
        "(SELECT count(*) FROM pending)>1",
        """(SELECT count(*) FROM pending WHERE slot<>47)>1
    OR (SELECT count(*) FROM pending WHERE slot=47)>1""",
    )
    return replace_once(
        guard,
        "q.slot NOT IN (17,21,25,29,33,37)",
        """q.slot NOT IN (17,47)
        OR (q.slot=47 AND NOT EXISTS (
            SELECT FROM gmi.evaluation_rosters r
            JOIN gmi.evaluation_tickets t ON t.study=r.study AND t.lane=2
            JOIN gmi.evaluation_tickets f ON f.study=r.study AND f.lane=1
            JOIN gmi.evaluation_drafts d ON d.ticket=f.ticket AND d.sealed_pair
                AND d.approved=f.stopped AND f.stopped<=t.opens
            JOIN gmi.model_queue mq ON mq.operation_id=t.ticket
                AND mq.owner_user_id=r.owner_id AND mq.kind='experiment'
                AND mq.state='cancelled' AND mq.finished_at=q.withdrawn
            JOIN gmi.source_turns tr ON tr.operation_id=t.ticket
                AND tr.owner_user_id=r.owner_id AND tr.provider='itad'
                AND tr.step='study-47' AND tr.purpose='experiment'
                AND tr.state='cancelled' AND tr.granted_at<=q.issued
                AND q.issued<tr.lease_until
                AND tr.finished_at BETWEEN q.issued AND q.withdrawn
            WHERE r.study=q.study AND r.samples[2]=q.sample AND r.stopped=q.withdrawn
              AND t.stopped=q.withdrawn AND q.stopped_at=q.withdrawn
              AND NOT EXISTS (SELECT FROM gmi.evaluation_positions x
                  WHERE x.ticket IN (f.ticket,t.ticket))
              AND NOT EXISTS (SELECT FROM gmi.evaluation_entries x
                  WHERE x.ticket IN (f.ticket,t.ticket))
              AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals x
                  WHERE x.ticket=t.ticket)
              AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements x
                  WHERE x.prior=t.binding)
              AND EXISTS (SELECT FROM gmi.evaluation_projections x
                  WHERE x.sample=q.sample OR x.ticket=t.ticket
                  HAVING array_agg(x.slot ORDER BY x.slot)=ARRAY[42,43]
                    AND bool_and(x.ticket=t.ticket AND x.sample=q.sample
                        AND x.prior=t.binding AND x.recorded<=q.issued))
              AND EXISTS (
                SELECT FROM gmi.evaluation_source_calls a
                LEFT JOIN gmi.evaluation_source_results b USING(permit)
                WHERE a.sample=q.sample
                HAVING array_agg(a.slot ORDER BY a.slot)=ARRAY[42,43,44,45,46,47]
                   AND count(b.permit)=5 AND bool_and(b.status=200))
              AND NOT EXISTS (SELECT FROM gmi.source_turns x
                  WHERE x.operation_id=t.ticket
                  AND x.state IN ('waiting','running'))))""",
    )


def eligible(owner: str, trial: str, study: str, permit: str) -> str:
    """Accept migration-owned SQL references, never runtime values or expressions."""
    for ref in (owner, trial, study, permit):
        if not re.fullmatch(r"[a-z_][a-z_0-9]*(?:\.[a-z_][a-z_0-9]*)?", ref):
            raise ValueError("Expected an internal SQL identifier.")
    return f"""EXISTS (
    WITH lookup_args AS (
        SELECT {owner} AS who_id, {trial} AS trial_key,
               {study} AS new_study, {permit} AS prior_permit
    )
    SELECT FROM lookup_args la
    JOIN gmi.evaluation_plans np ON np.study=la.new_study
        AND np.owner_id=la.who_id AND np.trial_id=la.trial_key
    JOIN gmi.evaluation_rosters nr ON nr.study=np.study
        AND nr.owner_id=np.owner_id AND nr.trial_id=np.trial_id
        AND nr.deadline=np.deadline AND cardinality(nr.samples)=2
    JOIN gmi.evaluation_packets nk ON nk.study=np.study
        AND np.seal=encode(sha256(nk.packet),'hex')
    CROSS JOIN LATERAL (SELECT convert_from(nk.packet,'UTF8')::jsonb doc) nw
    CROSS JOIN LATERAL (SELECT nw.doc#>'{{continuation,lookup_retry}}' pins) lk
    JOIN gmi.evaluation_plans op ON op.seal=lk.pins->>'prior_seal'
        AND op.owner_id=np.owner_id AND op.trial_id=np.trial_id
        AND op.study<>np.study AND op.withdrawn<=nr.opens
    JOIN gmi.evaluation_rosters rr ON rr.study=op.study
        AND rr.owner_id=op.owner_id AND rr.trial_id=op.trial_id
        AND rr.stopped=op.withdrawn AND rr.approval<>nr.approval
        AND cardinality(rr.samples)=2 AND NOT (rr.samples && nr.samples)
    JOIN gmi.evaluation_packets ok ON ok.study=op.study
        AND op.seal=encode(sha256(ok.packet),'hex')
    CROSS JOIN LATERAL (SELECT convert_from(ok.packet,'UTF8')::jsonb doc) ow
    JOIN gmi.evaluation_decisions wd ON wd.study=op.study
        AND wd.lane=-2 AND wd.decided=op.withdrawn
    JOIN gmi.evaluation_tickets fst ON fst.study=op.study AND fst.lane=1
        AND fst.ticket::text=ow.doc#>>'{{continuation,ticket}}'
    JOIN gmi.evaluation_drafts cited ON cited.ticket=fst.ticket
        AND cited.sealed_pair AND NOT cited.lookup_retry
        AND cited.approved=fst.stopped AND cited.expires=op.deadline
    JOIN gmi.evaluation_tickets snd ON snd.study=op.study AND snd.lane=2
        AND snd.stopped=op.withdrawn AND snd.opens>=fst.stopped
    JOIN gmi.model_queue mq ON mq.operation_id=snd.ticket
        AND mq.kind='experiment' AND mq.owner_user_id=op.owner_id
        AND mq.state='cancelled' AND mq.finished_at=op.withdrawn
    JOIN gmi.evaluation_source_windows win ON win.study=op.study
        AND win.sample=rr.samples[2] AND win.approval=rr.approval
        AND win.owner_id=op.owner_id AND win.trial_id=op.trial_id
        AND win.target=ow.doc#>>'{{order,selections,1,target}}'
        AND win.activated_at>=snd.opens AND win.stopped_at=op.withdrawn
    JOIN gmi.evaluation_source_calls gap ON gap.sample=win.sample
        AND gap.slot=47 AND gap.permit::text=la.prior_permit::text
    JOIN gmi.source_turns tr ON tr.operation_id=snd.ticket
        AND tr.owner_user_id=op.owner_id AND tr.purpose='experiment'
        AND tr.provider='itad' AND tr.step='study-47' AND tr.state='cancelled'
        AND tr.granted_at<=gap.issued AND gap.issued<tr.lease_until
        AND tr.finished_at BETWEEN gap.issued AND op.withdrawn
        AND tr.lease_until<=nr.opens
    WHERE lk.pins=jsonb_build_object('prior_seal',op.seal,'ticket',snd.ticket,
            'sample',win.sample,'permit',gap.permit,
            'authority',lk.pins->>'authority','history',lk.pins->>'history')
      AND (SELECT count(DISTINCT pin) FROM unnest(ARRAY[op.seal,np.seal,
            lk.pins->>'authority',lk.pins->>'history']) AS claims(pin)
            WHERE pin ~ '^[0-9a-f]{{64}}$' AND pin<>repeat('0',64))=4
      AND snd.ticket<>gap.permit AND snd.ticket<>win.sample
      AND gap.permit<>win.sample
      AND NOT (ow.doc->'continuation' ? 'lookup_retry')
      AND nw.doc->>'version'='paired-continuation-v1'
      AND ow.doc->>'version'='paired-continuation-v1'
      AND jsonb_typeof(nw.doc#>'{{continuation,sealed}}')='object'
      AND (nw.doc#>'{{continuation,sealed}}')-ARRAY['usage','case','ledger']
          =(ow.doc#>'{{continuation,sealed}}')-ARRAY['usage','case','ledger']
      AND nw.doc#>>'{{continuation,acquisition_seconds}}'='180'
      AND nw.doc#>'{{continuation,paths}}'=ow.doc#>'{{continuation,paths}}'
      AND nw.doc#>'{{continuation,paths}}'=
          '[[52,53,54,55,56,57],[42,43,44,45,46,47,48,49,52,53,54,55,56,57]]'::jsonb
      AND nw.doc#>>'{{targets,1,sample}}'=nr.samples[2]::text
      AND ow.doc#>>'{{targets,1,sample}}'=win.sample::text
      AND (nw.doc#>'{{targets,1}}')-ARRAY['sample','notice']
          =(ow.doc#>'{{targets,1}}')-ARRAY['sample','notice']
      AND (nw.doc#>'{{targets,0}}')-ARRAY['sample','notice']
          =(ow.doc#>'{{targets,0}}')-ARRAY['sample','notice']
      AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets xt
          WHERE xt.study=op.study AND xt.lane NOT IN (1,2))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_leases xl
          WHERE xl.ticket IN (fst.ticket,snd.ticket) AND xl.until_at>nr.opens)
      AND NOT EXISTS (SELECT FROM gmi.source_turns xt
          WHERE xt.operation_id=snd.ticket AND xt.state IN ('waiting','running'))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_positions xp
          WHERE xp.ticket IN (fst.ticket,snd.ticket))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_entries xe
          WHERE xe.ticket IN (fst.ticket,snd.ticket))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals xz
          WHERE xz.ticket=snd.ticket)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements xy
          WHERE xy.prior=snd.binding)
      AND EXISTS (
          SELECT FROM gmi.evaluation_source_calls xc
          LEFT JOIN gmi.evaluation_source_results xr USING(permit)
          WHERE xc.sample=win.sample
          HAVING array_agg(xc.slot ORDER BY xc.slot)=ARRAY[42,43,44,45,46,47]
             AND bool_and(xc.issued BETWEEN win.activated_at AND gap.issued
                 AND CASE WHEN xc.slot=47 THEN xr.permit IS NULL
                   ELSE (xr.status=200 AND xr.complete AND xr.cost_nano=0
                       AND xr.observed BETWEEN xc.issued AND gap.issued) IS TRUE END))
      AND EXISTS (
          SELECT FROM gmi.evaluation_projections xd
          WHERE xd.ticket=snd.ticket OR xd.sample=win.sample
          HAVING array_agg(xd.slot ORDER BY xd.slot)=ARRAY[42,43]
             AND bool_and(xd.ticket=snd.ticket AND xd.sample=win.sample
                 AND xd.prior=snd.binding
                 AND xd.recorded BETWEEN win.activated_at AND gap.issued))
      AND NOT EXISTS (
          SELECT FROM gmi.evaluation_drafts used
          JOIN gmi.evaluation_tickets xt ON xt.ticket=used.ticket
          WHERE used.lookup_retry AND used.predecessor=cited.predecessor
            AND xt.study<>np.study)
)"""
