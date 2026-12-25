"""SC160. Reconstruct a paid comparison reference from metadata only.

No new permission, charge, model or source read. The caller supplies an
independently reviewed use decision and the already verified SC159 registration.
This checks the closed ticket, not the new registration or draft endorsement.
"""

import json
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import Connection, text
from sqlalchemy.exc import MultipleResultsFound

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    Registration,
    SettledComparison,
)
from game_market_intel.services.experiment_continuation import Use
from game_market_intel.storage.postgresql import third_history
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION

# The restricted statement already hashes the response ID and includes both
# postings. Do not read request, response or source payloads to build a pin.
_METADATA = (
    """
SELECT book.record,t.ticket,root.evidence,root.head,s.proof,s.scope,s.review,
       s.receipt,s.inventory,s.checked,e.approved,a.head,a.recorded
FROM ("""
    + PROJECTION
    + """
) book
JOIN gmi.evaluation_plans p ON p.study=:study AND p.owner_id=:owner
    AND p.trial_id=:trial AND p.seal=:seal AND p.withdrawn<=transaction_timestamp()
JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.lane=2 AND t.stopped=p.withdrawn
JOIN gmi.evaluation_entries root ON root.ticket=t.ticket AND root.seq=1
    AND root.kind='collection' AND root.position=0 AND root.prior=t.binding
JOIN gmi.evaluation_source_proposals s ON s.ticket=t.ticket AND s.kind='strategy'
    AND s.prior=root.head
JOIN gmi.evaluation_source_endorsements e ON e.prior=s.prior
JOIN gmi.evaluation_entries a ON a.ticket=t.ticket AND a.seq=5
    AND a.kind='response' AND a.position=3 AND a.recorded<=t.stopped
WHERE current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
  AND p.withdrawn<=:opens AND transaction_timestamp()<:until
"""
)

# Recheck the candidate against the same terminal predicate as the gateway.
# The old seal binds the entire old packet. Check the original chain as well.
_CLOSED = (
    """
SELECT count(*)=1
FROM (SELECT CAST(:retry AS jsonb) pins,CAST(:owner AS uuid) who,
             CAST(:trial AS uuid) trial,CAST(:opens AS timestamptz) opens) replacement
CROSS JOIN LATERAL (SELECT 1
"""
    + third_history.CLOSED
    + """
    AND plan160.study=:study AND plan160.seal=:seal AND roster160.approval=:approval
    AND first160.ticket=:first AND plan160.withdrawn<=transaction_timestamp()
    AND oldpage160.page#>>'{continuation,sealed,seal}'=:original
    AND oldpage160.page#>>'{continuation,sealed,ticket}'=CAST(:task AS text)
    AND EXISTS (SELECT FROM gmi.evaluation_drafts d
        WHERE d.ticket=:task AND d.predecessor=link160.predecessor
          AND d.third_op=link160.third_op)
    AND clock_timestamp()<:until
) source
"""
)


def reference(
    reader: Connection,
    previous: Registration,
    *,
    opens: datetime,
    until: datetime,
    permission: Callable[[str], Use],
    renewed: LookupRetry | None = None,
) -> tuple[SettledComparison, Record]:
    """Use one dedicated UTC read-only snapshot and the original posting digest.

    The callback supplies a separate decision for this use. If the pair's
    renewed pins are not available yet, only the old pair is bound here.
    Admission must always check the complete final packet independently.
    """
    from tools.experiment_comparison_review import third_authority
    from tools.experiment_sealed_transfer import plan_history

    previous.pack()
    require_utc(opens)
    require_utc(until)
    link, paid, origin = previous.continuation, previous.comparison, previous.citation
    if (
        not link
        or not link.lookup_retry
        or not link.sealed
        or not paid
        or not origin
        or not previous.seal_retry
        or previous.third is not None
        or len(previous.targets) != 2
        or not previous.order.opens < opens < until
    ):
        raise PermissionError("Missing closed comparison predecessor.")
    retry = link.lookup_retry if renewed is None else renewed
    if retry.third is not None or (
        renewed is not None
        and (
            not renewed.comparison
            or not renewed.observer
            or not renewed.observer.citation
            or renewed.comparison.until != until
            or renewed.observer.citation.until != until
        )
    ):
        raise PermissionError("Wrong comparison renewal.")
    order = previous.order
    params = dict(
        owner=order.owner,
        trial=previous.trial,
        study=order.rules.study,
        approval=order.approval,
        seal=previous.seal,
        opens=opens,
        until=until,
    )
    plan_history(reader, dispatch=True)
    try:
        data = reader.execute(text(_METADATA), params).one_or_none()
    except MultipleResultsFound:
        raise PermissionError("Ambiguous comparison ledger.") from None
    if data is None:
        raise PermissionError("No closed comparison ledger.")
    raw, ticket, root, prior, proof, scope, review, receipt, inventory = data[:9]
    checked, approved, head, completed = data[9:]
    try:
        for stamp in (checked, approved, completed):
            require_utc(stamp)
        record = Record.model_validate_json(json.dumps(raw, allow_nan=False))
        balance = record.reconcile(calibrated_cost_policy())
    except (TypeError, ValueError):
        raise PermissionError("Unreconciled comparison ledger.") from None
    if (
        record.owner != order.owner
        or record.study != order.rules.study
        or record.approval != order.approval
        or record.sample != previous.targets[1].sample
        or record.slot != 3
        or record.state != "answered"
        or not record.consumed
        or balance != (0, record.consumed)
        or record.request is None
        or record.response is None
        or record.evidence is None
        or record.issued is None
        or record.dispatched is None
        or record.consumed > previous.budget.items[2]
        or paid.consumed + record.consumed > previous.budget.phases[0]
        or root != origin.proof
        or not order.opens <= checked <= approved <= record.issued
        or not record.dispatched <= completed < min(order.closes, opens)
    ):
        raise PermissionError("Wrong third answer, clock or charge.")
    ledger = digest(record.model_dump(mode="json"))
    authority = third_authority(
        prior_seal=previous.seal,
        head=head,
        ledger=ledger,
        opens=opens,
        until=until,
        use=permission(ledger),
    )
    try:
        third = SettledComparison(
            version="settled-comparison-v1",
            prior_seal=previous.seal,
            ticket=ticket,
            sample=record.sample,
            operation=record.operation,
            head=head,
            root=root,
            root_head=prior,
            strategy_proof=proof,
            scope=scope,
            review=review,
            receipt=receipt,
            inventory=inventory,
            checked=checked,
            approved=approved,
            completed=completed,
            request=record.request,
            response=record.evidence,
            response_hash=record.response,
            consumed=record.consumed,
            ledger=ledger,
            authority=authority,
        )
        pins = retry.model_copy(update={"third": third}).model_dump_json()
        LookupRetry.model_validate_json(pins)
    except (TypeError, ValueError):
        raise PermissionError("Invalid comparison reference.") from None
    verified = reader.execute(
        text(_CLOSED),
        {
            **params,
            "retry": pins,
            "first": link.ticket,
            "task": link.sealed.ticket,
            "original": link.sealed.seal,
        },
    ).scalar_one_or_none()
    if verified is not True:
        raise PermissionError("Unconfirmed comparison closure.")
    return third, record
