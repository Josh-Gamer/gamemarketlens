"""SC155. Verify the closed registration, released hold and spent source permits.

The withdrawn ticket stays stopped. Only the first-lane proof, immutable
second-lane sources and the two older answers count as completed work.
"""

from game_market_intel.storage.postgresql import (
    citation_handoff,
    citation_history,
    comparison_history,
    comparison_resume_upgrade,
    lookup_retry_upgrade,
    observer_retry_upgrade,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The single release is possible only in the migration. The ordinary money
# function still refuses every release following a dispatch registration.
CLOSED = (
    """
FROM gmi.evaluation_plans retired
JOIN gmi.evaluation_packets record155 ON record155.study=retired.study
    AND encode(sha256(record155.packet),'hex')=retired.seal
CROSS JOIN LATERAL (SELECT convert_from(record155.packet,'UTF8')::jsonb page
    OFFSET 0) oldpage
CROSS JOIN LATERAL (SELECT oldpage.page#>'{continuation,lookup_retry}' pins) original155
JOIN gmi.evaluation_rosters spent155 ON spent155.study=retired.study
    AND spent155.owner_id=retired.owner_id AND spent155.trial_id=retired.trial_id
    AND spent155.stopped=retired.withdrawn AND cardinality(spent155.samples)=2
    AND spent155.deadline=retired.deadline
JOIN gmi.evaluation_decisions stop155 ON stop155.study=retired.study
    AND stop155.lane=-2 AND stop155.decided=retired.withdrawn
JOIN gmi.evaluation_tickets first155 ON first155.study=retired.study AND first155.lane=1
    AND first155.ticket::text=oldpage.page#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts link155 ON link155.ticket=first155.ticket
    AND link155.citation_retry AND NOT link155.dispatch_retry
    AND link155.approved=first155.stopped AND link155.expires=retired.deadline
JOIN gmi.evaluation_tickets second155 ON second155.study=retired.study
    AND second155.lane=2 AND second155.opens>=first155.stopped
    AND second155.stopped=retired.withdrawn
JOIN gmi.model_queue queue155 ON queue155.operation_id=second155.ticket
    AND queue155.owner_user_id=retired.owner_id AND queue155.kind='experiment'
    AND queue155.state='cancelled' AND queue155.finished_at=retired.withdrawn
JOIN gmi.evaluation_positions op155 ON op155.ticket=second155.ticket
    AND op155.position=3 AND op155.slot=3 AND op155.sample=spent155.samples[2]
JOIN gmi.evaluation_holds hold155 ON hold155.operation=op155.operation
    AND hold155.dispatched IS NOT NULL AND hold155.response_id IS NULL
JOIN gmi.evaluation_contacts reg155 ON reg155.operation=op155.operation
    AND reg155.ordinal=0 AND reg155.checked IS NULL AND reg155.received IS NULL
    AND reg155.fingerprint IS NULL AND reg155.status IS NULL
    AND reg155.issued BETWEEN hold155.dispatched AND retired.withdrawn
JOIN gmi.evaluation_entries intent155 ON intent155.ticket=second155.ticket
    AND intent155.seq=4 AND intent155.kind='dispatch' AND intent155.position=3
    AND intent155.head=reg155.head AND intent155.evidence=op155.pin
    AND intent155.worker=reg155.worker AND intent155.generation=reg155.generation
JOIN gmi.evaluation_entries req155 ON req155.ticket=second155.ticket
    AND req155.seq=3 AND req155.kind='request' AND req155.position=3
    AND req155.head=intent155.prior AND req155.checksum=op155.request
    AND req155.evidence=op155.pin
JOIN gmi.evaluation_results result155 ON result155.operation=op155.operation
    AND result155.state='released' AND result155.consumed=0 AND result155.bill IS NULL
    AND result155.evidence=op155.pin AND result155.recorded>=retired.withdrawn
    AND result155.recorded<=replacement.opens
JOIN gmi.evaluation_postings deb155 ON deb155.operation=op155.operation
    AND deb155.reason='reserve' AND deb155.held_change=242788000
    AND deb155.spent_change=0 AND deb155.account_day=hold155.account_day
JOIN gmi.evaluation_postings rel155 ON rel155.operation=op155.operation
    AND rel155.reason='release' AND rel155.held_change=-deb155.held_change
    AND rel155.spent_change=0 AND rel155.account_day=deb155.account_day
    AND rel155.prior=deb155.balances AND rel155.balances=deb155.prior
JOIN gmi.evaluation_source_windows win155 ON win155.study=retired.study
    AND win155.sample=spent155.samples[2] AND win155.owner_id=retired.owner_id
    AND win155.trial_id=retired.trial_id AND win155.approval=spent155.approval
    AND win155.activated_at>=second155.opens
JOIN gmi.evaluation_entries root155 ON root155.ticket=second155.ticket
    AND root155.seq=1 AND root155.kind='collection' AND root155.position=0
    AND root155.prior=second155.binding
    AND root155.evidence=original155.pins#>>'{observer,citation,proof}'
JOIN gmi.evaluation_entries mark155 ON mark155.ticket=second155.ticket
    AND mark155.seq=2 AND mark155.kind='strategy' AND mark155.position=2
    AND mark155.prior=root155.head AND mark155.head=req155.prior
    AND mark155.recorded BETWEEN win155.stopped_at AND req155.recorded
    AND mark155.recorded<second155.deadline
JOIN """
    + citation_handoff.EFFECTIVE
    + """ signed155
    ON signed155.ticket=second155.ticket AND signed155.kind='collection'
    AND signed155.rights=link155.rights AND signed155.prior=root155.prior
    AND signed155.proof=root155.evidence AND signed155.checked>=win155.activated_at
    AND root155.recorded<signed155.checked+interval '180 seconds'
JOIN gmi.evaluation_source_endorsements vote155 ON vote155.prior=signed155.prior
    AND vote155.approved BETWEEN signed155.proposed AND root155.recorded
    AND vote155.accepted_tx<>signed155.issued_tx
JOIN gmi.evaluation_source_proposals pages155 ON pages155.ticket=second155.ticket
    AND pages155.kind='strategy' AND pages155.prior=root155.head
    AND pages155.rights=link155.rights AND pages155.proof=mark155.evidence
JOIN gmi.evaluation_source_endorsements seen155 ON seen155.prior=pages155.prior
    AND seen155.approved BETWEEN pages155.proposed AND win155.stopped_at
    AND seen155.accepted_tx<>pages155.issued_tx
JOIN gmi.evaluation_projections group155 ON group155.ticket=second155.ticket
    AND group155.sample=win155.sample AND group155.prior=root155.head
    AND group155.slot=54 AND group155.recorded<=pages155.checked
    AND pages155.inventory=encode(sha256(convert_to(
        '54/'||encode(group155.checksum,'hex'),'UTF8')),'hex')
JOIN LATERAL (
    SELECT min(perm.issued) started
    FROM gmi.evaluation_source_calls perm
    LEFT JOIN gmi.evaluation_source_results outcome USING(permit)
    WHERE perm.sample=ANY(spent155.samples)
    HAVING array_agg(perm.slot ORDER BY perm.slot)=ARRAY[54,55,56,57]
       AND bool_and((perm.sample=win155.sample AND perm.binding=group155.binding
            AND perm.issued>=root155.recorded AND outcome.complete
            AND outcome.status=200 AND outcome.cost_nano=0 AND outcome.received>0
            AND outcome.observed BETWEEN perm.issued AND group155.recorded) IS TRUE)
) approved155 ON mark155.recorded<approved155.started+interval '180 seconds'
WHERE retired.seal=replacement.pins->>'dispatch_retry'
    AND retired.owner_id=replacement.who AND retired.trial_id=replacement.trial
    AND retired.withdrawn<=replacement.opens
    AND replacement.pins ? 'citation_retry'
    AND original155.pins=jsonb_set(jsonb_set(jsonb_set(jsonb_set(
        replacement.pins-'dispatch_retry','{history}',original155.pins->'history'),
        '{comparison,authority}',original155.pins#>'{comparison,authority}'),
        '{comparison,until}',original155.pins#>'{comparison,until}'),
        '{observer,citation,until}',original155.pins#>'{observer,citation,until}')
    AND (original155.pins#>>'{comparison,until}')::timestamptz=retired.deadline
    AND (original155.pins#>>'{observer,citation,until}')::timestamptz=retired.deadline
    AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts extra
        WHERE extra.operation=op155.operation AND extra.ordinal<>0)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks extra
        WHERE extra.ticket=second155.ticket AND extra.reason='confirm')
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions extra
        WHERE extra.ticket IN (first155.ticket,second155.ticket)
          AND extra.operation<>op155.operation)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries extra
        WHERE extra.ticket=first155.ticket OR extra.ticket=second155.ticket
          AND extra.seq NOT BETWEEN 1 AND 4)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_postings extra
        WHERE extra.operation=op155.operation AND extra.reason='settle')
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases extra
        WHERE extra.ticket=second155.ticket AND extra.until_at>replacement.opens)
"""
)


def inventory(previous: str, seal: str) -> str:
    """Extend the frame fingerprint by precisely four previous permits."""
    return replace_once(
        previous,
        "HAVING count(*)=CASE WHEN",
        f"""   OR c.sample=(SELECT r.samples[2] FROM gmi.evaluation_rosters r
            JOIN gmi.evaluation_plans pr USING(study) WHERE pr.seal={seal})
        HAVING count(*)=CASE WHEN {seal} IS NOT NULL THEN 28 WHEN""",
    )


_KEY = "'{continuation,lookup_retry,dispatch_retry}'"
_HAS = "((nw.doc#>'{continuation,lookup_retry}' ? 'dispatch_retry') IS TRUE)"
_OLD = comparison_history.inventory(
    "w.sample",
    lookup_retry_upgrade._RETRY,
    observer_retry_upgrade._SAMPLE,
    comparison_resume_upgrade._SAMPLE,
)


def _history() -> str:
    sql = replace_once(
        citation_history.HISTORY, _OLD, inventory(_OLD, f"fresh#>>{_KEY}")
    )
    sql = replace_once(
        sql,
        "-'citation_retry' pins",
        "-ARRAY['citation_retry','dispatch_retry'] pins",
    )
    prior = "AND (used.citation_retry OR NOT " + citation_history._HAS + "))"
    sql = replace_once(
        sql, prior, prior[:-1] + f" AND (used.dispatch_retry OR NOT {_HAS}))"
    )
    # SC153 keeps the 24-permit digest it signed. SC155 is charged all 28.
    sql = replace_once(
        sql,
        "SELECT fresh#>'{continuation,lookup_retry}' pins,",
        f"""SELECT CASE WHEN fresh#>>{_KEY} IS NULL
            THEN fresh#>'{{continuation,lookup_retry}}'
            ELSE jsonb_set((fresh#>'{{continuation,lookup_retry}}')-'dispatch_retry',
                '{{history}}',to_jsonb({_OLD})) END pins,""",
    )
    return (
        sql
        + f"""
    AND (NOT ((fresh#>'{{continuation,lookup_retry}}' ? 'dispatch_retry') IS TRUE)
      OR EXISTS (
        SELECT FROM (SELECT fresh#>'{{continuation,lookup_retry}}' pins,
            new_plan.owner_id who,new_plan.trial_id trial,next_roster.opens) replacement
        CROSS JOIN LATERAL (SELECT link155.predecessor,link155.third_op,
            spent155.samples,oldpage.page,original155.pins
{CLOSED}
        ) paid155
        WHERE paid155.predecessor=completed.predecessor
          AND paid155.third_op=completed.third_op
          AND paid155.pins->>'history'={_OLD}
          AND NOT (paid155.samples && next_roster.samples)
          AND (paid155.page#>'{{continuation,sealed}}')-ARRAY['usage','case','ledger']
              =link-ARRAY['usage','case','ledger']
          AND paid155.page#>'{{continuation,paths}}'=fresh#>'{{continuation,paths}}'
          AND (paid155.page#>'{{targets,1}}')-ARRAY['sample','notice']
              =(fresh#>'{{targets,1}}')-ARRAY['sample','notice']))
"""
    )


HISTORY = _history()
HISTORY_QUERY = replace_once(
    citation_history.HISTORY_QUERY, citation_history.HISTORY, HISTORY
)
