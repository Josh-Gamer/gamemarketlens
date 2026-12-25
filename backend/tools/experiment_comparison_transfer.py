"""SC153. Independently match the closed SC152 ledger without reading bodies.

The previous inspection owns the normalized answer and collection pins.
Only non-content metadata is available to this reader. This cannot approve
the two unsigned projections, refund a permit or authorize a new request.
"""

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Row, text

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    LookupRetry,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql.comparison_history import PAID_METADATA
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION

# Before registration, prove closure as of this snapshot. During admission
# confirm the actual new packet and its opening time instead. The original
# marker and cited collection are rechecked against their own old decision.
_READ = """
SELECT d.consent,ref1.ticket,page->>'deployment',ref1.binding,d.basis,
       d.rights,d.carry,d.expires,hist.study,hist.approval,
       win2.sample,ref2.ticket,ref2.stopped,journal.heads[7],journal.stamps[7],
       journal.sums[2],journal.sums[5],charges.ops,charges.spent,
       turns.permits,turns.checksums,
       (SELECT jsonb_agg(jsonb_build_array(c.permit,c.binding,c.issued,
            x.observed,x.status,x.received,x.complete,x.cost_nano) ORDER BY c.slot)
        FROM gmi.evaluation_source_calls c
        JOIN gmi.evaluation_source_results x USING(permit) WHERE c.sample=win2.sample)
FROM (SELECT CAST(:prefix AS jsonb) pin) cp
JOIN gmi.evaluation_plans p ON p.seal=cp.pin->>'prior_seal'
    AND p.owner_id=:owner AND p.trial_id=:trial
JOIN gmi.evaluation_packets k ON k.study=p.study
    AND encode(sha256(k.packet),'hex')=p.seal
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb page) archive
JOIN gmi.evaluation_rosters hist ON hist.study=p.study AND hist.stopped=p.withdrawn
    AND hist.deadline=p.deadline AND hist.owner_id=p.owner_id
    AND hist.trial_id=p.trial_id AND cardinality(hist.samples)=2
JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
    AND stop.decided=p.withdrawn
JOIN gmi.evaluation_tickets ref1 ON ref1.study=p.study AND ref1.lane=1
    AND ref1.ticket::text=page#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts d ON d.ticket=ref1.ticket AND d.sealed_pair
    AND d.lookup_retry AND d.observer_retry AND d.approved=ref1.stopped
    AND d.expires=p.deadline
    AND NOT coalesce((to_jsonb(d)->>'comparison_retry')::boolean,false)
JOIN gmi.evaluation_drafts orig ON orig.ticket=:previous AND orig.rechecked19
    AND NOT orig.sealed_pair AND orig.predecessor=d.predecessor
    AND orig.third_op=d.third_op
JOIN gmi.evaluation_tickets ref2 ON ref2.study=p.study AND ref2.lane=2
    AND ref2.stopped=p.withdrawn AND ref2.opens>=ref1.stopped
JOIN gmi.model_queue job ON job.operation_id=ref2.ticket AND job.kind='experiment'
    AND job.state='cancelled' AND job.owner_user_id=p.owner_id
    AND job.finished_at=p.withdrawn
JOIN gmi.evaluation_source_windows win2 ON win2.study=p.study
    AND win2.sample=hist.samples[2] AND win2.approval=hist.approval
    AND win2.owner_id=p.owner_id AND win2.trial_id=p.trial_id
    AND win2.activated_at>=ref2.opens AND win2.stopped_at=p.withdrawn
JOIN gmi.evaluation_source_proposals mark ON mark.ticket=ref2.ticket
    AND mark.kind='collection' AND mark.prior=ref2.binding
    AND mark.checked>=win2.activated_at AND mark.rights=d.rights
    AND mark.proof=page#>>'{continuation,lookup_retry,observer,citation,proof}'
    AND mark.scope=page#>>'{continuation,lookup_retry,observer,citation,scope}'
    AND mark.receipt=page#>>'{continuation,lookup_retry,observer,citation,receipt}'
    AND mark.inventory=page#>>'{continuation,lookup_retry,observer,citation,inventory}'
    AND mark.review=page#>>'{continuation,lookup_retry,observer,citation,review}'
JOIN gmi.evaluation_source_endorsements signoff ON signoff.prior=mark.prior
    AND signoff.approved>=mark.proposed AND signoff.accepted_tx<>mark.issued_tx
JOIN LATERAL (
    SELECT transaction_timestamp() opens WHERE CAST(:destination AS uuid) IS NULL
    UNION ALL
    SELECT r.opens FROM gmi.evaluation_plans n
    JOIN gmi.evaluation_packets nk ON nk.study=n.study
        AND encode(sha256(nk.packet),'hex')=n.seal
    JOIN gmi.evaluation_rosters r ON r.study=n.study AND r.deadline=n.deadline
    WHERE n.owner_id=p.owner_id AND n.trial_id=p.trial_id AND n.seal=:fresh
        AND n.deadline=(cp.pin->>'until')::timestamptz
        AND convert_from(nk.packet,'UTF8')::jsonb#>>'{continuation,ticket}'
            =CAST(:destination AS uuid)::text
        AND convert_from(nk.packet,'UTF8')::jsonb#>'{continuation,lookup_retry}'
            =CAST(:retry AS jsonb)
        AND (convert_from(nk.packet,'UTF8')::jsonb ? 'frozen')
            =(CAST(:frozen_ticket AS uuid) IS NOT NULL)
) nr ON p.withdrawn<=nr.opens
"""
_GUARDS = """
WHERE current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
  AND p.withdrawn<=transaction_timestamp()
  AND page#>>'{continuation,sealed,ticket}'=orig.ticket::text
  AND page#>>'{continuation,sealed,seal}'=:original_seal
  AND page#>>'{targets,1,sample}'=win2.sample::text
  AND page#>>'{order,selections,1,target}'=win2.target
  AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets t
      WHERE t.study=p.study AND t.lane NOT IN (1,2))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_leases l
      WHERE l.ticket=ref2.ticket AND l.until_at>nr.opens)
  AND NOT EXISTS (SELECT FROM gmi.source_turns s
      WHERE s.operation_id IN (ref1.ticket,ref2.ticket)
        AND s.state IN ('waiting','running'))
  AND (SELECT count(*) FROM gmi.evaluation_source_proposals a
      WHERE a.ticket IN (ref1.ticket,ref2.ticket))=1
  AND (SELECT count(*) FROM gmi.evaluation_projections a
      WHERE a.ticket IN (ref1.ticket,ref2.ticket) OR a.sample=ANY(hist.samples))=2
  AND NOT EXISTS (SELECT FROM gmi.evaluation_drafts x
      WHERE x.predecessor=d.predecessor
        AND coalesce((to_jsonb(x)->>'comparison_retry')::boolean,false)
        AND x.ticket IS DISTINCT FROM CAST(:destination AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:abandoned AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:retired AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:registered AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:operator_ticket AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:seal_ticket AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:third_ticket AS uuid)
        AND x.ticket IS DISTINCT FROM CAST(:frozen_ticket AS uuid))
"""


def _trace(owner: UUID, row: Row[Any], prefix: ComparisonPrefix) -> None:
    """Rebuild the historical receipt from the two physical call positions."""
    calls = contacts((HISTORY, HISTORY + 1))
    rows = row[21]
    if len(rows) != 2 or any(len(item) != 8 for item in rows):
        raise PermissionError("Incomplete comparison observations.")
    receipts = tuple(
        Attempt(
            call=call,
            permit=UUID(item[0]),
            scope=item[1],
            issued=datetime.fromisoformat(item[2]),
            observed=datetime.fromisoformat(item[3]),
            status=item[4],
            received=item[5],
            complete=item[6],
            cost_nano=item[7],
        )
        for call, item in zip(calls, rows, strict=True)
    )
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=owner,
        study=row[8],
        approval=row[9],
        sample=prefix.sample,
        receipts=receipts,
    )
    if (
        tuple(r.permit for r in receipts) != prefix.permits
        or receipts[0].observed is None
        or receipts[0].observed > receipts[1].issued
        or not all(r.received for r in receipts)
    ):
        raise PermissionError("Different comparison receipt order.")
    trace.compare(
        calls,
        expected=prefix.receipt,
        bindings=tuple(r.scope for r in receipts),
        seen=set(),
        start=prefix.completed,
        end=row[12],
    )


def _ledger(
    reader: Connection, owner: UUID, row: Row[Any], prefix: ComparisonPrefix
) -> None:
    scope = {"owner": owner, "study": row[8], "approval": row[9]}
    records = tuple(
        Record.model_validate_json(json.dumps(item, allow_nan=False))
        for item in reader.execute(text(PROJECTION), scope).scalars()
    )
    verify_book(owner, row[8], row[9], prefix, records)


def verify_book(
    owner: UUID,
    study: UUID,
    approval: str,
    prefix: ComparisonPrefix,
    records: tuple[Record, ...],
) -> None:
    """Require the same two ordered, reconciled observations at each review."""
    if (
        len(records) != 2
        or tuple(r.operation for r in records) != prefix.operations
        or tuple(r.request for r in records) != prefix.inputs
        or tuple(r.slot for r in records) != (1, 2)
        or any(
            r.study != study
            or r.approval != approval
            or r.owner != owner
            or r.sample != prefix.sample
            or r.state != "answered"
            for r in records
        )
        or digest([prefix.prior_seal, prefix.head, [r.binding() for r in records]])
        != prefix.ledger
    ):
        raise PermissionError("Different comparison ledger.")
    policy = calibrated_cost_policy()
    if sum(r.reconcile(policy)[1] for r in records) != prefix.consumed:
        raise PermissionError("Different comparison charges.")


def read(
    reader: Connection,
    old: Decision,
    trial: UUID,
    prefix: ComparisonPrefix,
    current: Decision | None,
    retry: LookupRetry,
    *,
    abandoned: UUID | None = None,
    retired: UUID | None = None,
    registered: UUID | None = None,
    operator: UUID | None = None,
    sealing: UUID | None = None,
    third: UUID | None = None,
    frozen: UUID | None = None,
) -> Row[Any]:
    """Use the caller's single independent transaction for every comparison."""
    if retired is not None and (
        abandoned is None
        or retired in (old.ticket, abandoned, current.ticket if current else None)
        or (current and not retry.dispatch_retry)
    ):
        raise PermissionError("Unverified retired predecessor.")
    # The caller has matched the closed registration independently. Only that
    # predecessor can coexist with the current destination, never a sibling.
    if current and (retry.registered_retry is None) != (registered is None):
        raise PermissionError("Missing or unexpected registered predecessor.")
    if registered is not None and (
        not isinstance(registered, UUID)
        or not registered.int
        or not retired
        or registered in (old.ticket, abandoned, retired)
        or (current and registered == current.ticket)
        or registered in prefix.identities
    ):
        raise PermissionError("Unverified registered predecessor.")
    if current and (retry.operator_retry is None) != (operator is None):
        raise PermissionError("Missing or unexpected operator predecessor.")
    if operator is not None and (
        not isinstance(operator, UUID)
        or not operator.int
        or not registered
        or operator in (old.ticket, abandoned, retired, registered)
        or (current and operator == current.ticket)
        or operator in prefix.identities
        or operator in retry.identities
    ):
        raise PermissionError("Unverified operator predecessor.")
    if current and (retry.seal_retry is None) != (sealing is None):
        raise PermissionError("Missing or unexpected signed predecessor.")
    if sealing is not None and (
        not isinstance(sealing, UUID)
        or not sealing.int
        or not operator
        or sealing in (old.ticket, abandoned, retired, registered, operator)
        or (current and sealing == current.ticket)
        or sealing in prefix.identities
        or sealing in retry.identities
    ):
        raise PermissionError("Unverified signed predecessor.")
    if current and (retry.third is None) != (third is None):
        raise PermissionError("Missing or unexpected paid third predecessor.")
    if third is not None and (
        not isinstance(third, UUID)
        or not third.int
        or not sealing
        or third in (old.ticket, abandoned, retired, registered, operator, sealing)
        or (current and third == current.ticket)
        or third in prefix.identities
        or third in retry.identities
    ):
        raise PermissionError("Unverified paid third predecessor.")
    if frozen is not None and (
        not isinstance(frozen, UUID)
        or not frozen.int
        or not third
        or frozen in (old.ticket, abandoned, retired, registered)
        or frozen in (operator, sealing, third)
        or (current and frozen == current.ticket)
        or frozen in prefix.identities
        or frozen in retry.identities
    ):
        raise PermissionError("Unverified frozen predecessor.")
    row = reader.execute(
        text(_READ + PAID_METADATA + _GUARDS),
        {
            "owner": old.owner,
            "trial": trial,
            "previous": old.ticket,
            "original_seal": old.seal,
            "prefix": prefix.model_dump_json(),
            "destination": current.ticket if current else None,
            "abandoned": abandoned,
            "retired": retired,
            "seal_ticket": sealing,
            "third_ticket": third,
            "frozen_ticket": frozen,
            "operator_ticket": operator,
            "registered": registered,
            "fresh": current.seal if current else None,
            "retry": retry.model_dump_json() if current else None,
        },
    ).one_or_none()
    if (
        row is None
        or len(row) != 22
        or row[10] != prefix.sample
        or row[11] != prefix.ticket
        or row[13] != prefix.head
        or row[14] != prefix.completed
        or tuple(row[15:17]) != prefix.inputs
        or row[17] != list(map(str, prefix.operations))
        or row[18] != prefix.consumed
        or row[19] != list(map(str, prefix.permits))
        or row[20] != list(prefix.checksums)
    ):
        raise PermissionError("No exact closed comparison prefix.")
    try:
        _trace(old.owner, row, prefix)
        _ledger(reader, old.owner, row, prefix)
    except (ValueError, TypeError, IndexError):
        raise PermissionError("Invalid comparison accounting metadata.") from None
    return row
