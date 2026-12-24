"""SC137. Compare a separately verified source manifest with the service proposal.

The owner connection is read only and handles digests alone here. The caller
owns the independently checked evidence, transaction boundaries and one-shot
authority. In particular a missing acknowledgement is never permission to retry.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_source_review import Phase, Proposal, Witness
from game_market_intel.storage.postgresql import dispatch_reference_sql
from game_market_intel.storage.postgresql.citation_handoff import EFFECTIVE
from game_market_intel.storage.postgresql.evaluation_source_review import inventory
from game_market_intel.storage.postgresql.observer_history import CLOSED
from tools.experiment_reference_operator import Evidence
from tools.experiment_sealed_transfer import plan_history
from tools.experiment_source_timing import check_pin

# CLOSED checks all eight results, the three ordered slots and their aggregate
# digest, the old stopped ticket and the absence of a prior endorsement.
# Do not hash or return content. The cutoff is from the original inspection.
_CLOSED = text(f"""
SELECT z.prior,z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,
       ARRAY(SELECT encode(d.checksum,'hex') FROM gmi.evaluation_projections d
             WHERE d.ticket=other.ticket ORDER BY d.slot)
{CLOSED}
  AND current_setting('transaction_read_only')='on'
  AND b.owner_id=:owner AND b.trial_id=:trial AND b.seal=:prior_seal
  AND b.withdrawn<=:opens AND released<=:opens AND b.study<>:study
  AND other.ticket=:old_ticket AND w.sample=:old_sample
  AND :cutoff BETWEEN (SELECT max(c.issued) FROM gmi.evaluation_source_calls c
                       WHERE c.sample=w.sample)
                  AND (SELECT d.recorded FROM gmi.evaluation_projections d
                       WHERE d.ticket=other.ticket AND d.slot=47)
  AND z.checked BETWEEN :cutoff AND z.proposed
""")


def cited_inventory(reader: Connection, packet: Registration) -> Hash:
    """Reconcile metadata only. Neither a fresh observation nor a signature."""
    packet.pack()
    link, item = packet.continuation, packet.citation
    retry = link.lookup_retry if link else None
    old = retry.observer if retry else None
    if (
        item is None
        or old is None
        or not reader.in_transaction()
        or reader.in_nested_transaction()
    ):
        raise PermissionError("Missing closed source inspection.")
    row = reader.execute(
        _CLOSED,
        dict(
            owner=packet.order.owner,
            trial=packet.trial,
            prior_seal=old.prior_seal,
            opens=packet.order.opens,
            study=packet.order.rules.study,
            old_ticket=old.ticket,
            old_sample=old.sample,
            cutoff=item.cutoff,
        ),
    ).one_or_none()
    if row is None or tuple(row) != (
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.proof,
        item.inventory,
        list(item.checksums),
    ):
        raise PermissionError("Closed source fingerprints differ.")
    return item.inventory


def cited_proposal(packet: Registration, ticket: Ticket, checked: datetime) -> Proposal:
    """Rebind verified fingerprints to the new ticket and use time only."""
    item, link = packet.citation, packet.continuation
    require_utc(checked)
    if (
        item is None
        or link is None
        or link.lookup_retry is None
        or ticket.lane != 2
        or ticket.stopped is not None
        or ticket.ticket in link.lookup_retry.identities
        or not packet.order.opens <= ticket.opens <= checked < ticket.deadline
        or ticket.deadline > item.until
    ):
        raise PermissionError("Unrelated or expired source citation.")
    return Proposal.cited(item, ticket.binding, checked)


_RETAINED = text(f"""
SELECT former.inventory, former.scope, former.receipt,
       fresh_z.checked, fresh_z.proposed, decision.approved, root_mark.recorded
{dispatch_reference_sql._MATERIAL}
WHERE current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND live.ticket=:ticket AND live.study=:study AND live.lane=2
  AND live.binding=:binding AND live.stopped IS NULL AND reg.owner_id=:owner
  AND reg.trial_id=:trial AND auth.rights=:rights AND win.sample=:sample
  AND old_case.seal=:previous AND encode(sha256(k.packet),'hex')=:seal
  AND coalesce((to_jsonb(auth)->>'registered_retry')::boolean,false)
      =CAST(:registered AS boolean)
  AND coalesce((to_jsonb(auth)->>'operator_retry')::boolean,false)
      =CAST(:operator_retry AS boolean)
  AND coalesce((to_jsonb(auth)->>'seal_retry')::boolean,false)
      =CAST(:seal_retry AS boolean)
  AND root_mark.head=:head AND root_mark.recorded<=:checked
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=:sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=:sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_projections
                  WHERE ticket=:ticket OR sample=:sample)
  AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=:ticket)
""")


def retained_inventory(
    reader: Connection,
    packet: Registration,
    ticket: Ticket,
    head: Hash,
    checked: datetime,
    *,
    rights: Hash,
    scope: Hash,
    receipt: Hash,
    approved: tuple[Witness, datetime] | None = None,
) -> Hash:
    """Bind the old signed page group to the newly signed root, metadata only."""
    require_utc(checked)
    if (
        not packet.dispatch_retry
        or ticket.lane != 2
        or ticket.stopped is not None
        or not ticket.opens <= checked < ticket.deadline
        or not reader.in_transaction()
        or reader.in_nested_transaction()
    ):
        raise PermissionError("Missing independent retained strategy snapshot.")
    check_pin(scope)
    check_pin(receipt)
    plan_history(reader, dispatch=True)
    row = reader.execute(
        _RETAINED,
        dict(
            owner=packet.order.owner,
            study=packet.order.rules.study,
            trial=packet.trial,
            seal=packet.seal,
            ticket=ticket.ticket,
            binding=ticket.binding,
            sample=packet.targets[1].sample,
            previous=packet.dispatch_retry,
            registered=packet.registered_retry is not None,
            operator_retry=packet.operator_retry is not None,
            seal_retry=packet.seal_retry is not None,
            rights=rights,
            head=head,
            checked=checked,
        ),
    ).one_or_none()
    if (
        row is None
        or tuple(row[1:3]) != (scope, receipt)
        or not isinstance(row[0], str)
    ):
        raise PermissionError("Different historical strategy.")
    if approved is not None:
        root, recorded = approved
        if tuple(row[3:]) != (root.checked, root.proposed, root.approved, recorded):
            raise PermissionError("Different signed target reference.")
    check_pin(row[0])
    return row[0]


@dataclass(frozen=True, repr=False)
class Review:
    authority: Evidence
    ticket: Ticket
    phase: Phase
    request: UUID
    expected: Proposal
    projections: Hash
    first: datetime
    observed: datetime
    until: datetime
    retained_scope: Hash | None = None

    @property
    def key(self) -> Hash:
        return digest(
            [
                "paired-source-endorsement-v1",
                self.authority.approval,
                str(self.authority.trial),
                self.ticket.model_dump(mode="json"),
                self.phase,
                str(self.request),
                self.expected.model_dump(mode="json"),
                self.projections,
                self.first.isoformat(),
                self.observed.isoformat(),
                self.until.isoformat(),
                *((self.retained_scope,) if self.retained_scope is not None else ()),
            ]
        )

    def parameters(self, packet: Registration) -> dict[str, object]:
        self.authority.check(packet)
        self.authority.fields()
        ticket, source, grant = self.ticket, self.expected, self.authority.expected
        ticket.schedule(packet.order)
        ticket.references(packet)
        for stamp in (self.first, source.checked, self.observed, self.until):
            require_utc(stamp)
        item = packet.citation
        if packet.dispatch_retry and self.phase == "strategy" and ticket.lane == 2:
            if self.retained_scope is None or source.checked != self.first:
                raise PermissionError("Unbound or mistimed comparison reference.")
            check_pin(self.retained_scope)
        elif self.retained_scope is not None:
            raise PermissionError("Unexpected comparison reference.")
        if (
            item
            and self.phase == "collection"
            and (
                source != cited_proposal(packet, ticket, self.first)
                or self.projections != item.inventory
            )
        ):
            raise PermissionError("Source citation differs from frozen evidence.")
        if (
            not self.request.int
            or self.request
            in (grant.request, ticket.ticket, grant.origin, *grant.operations)
            or self.phase not in ("collection", "strategy")
            or not 1 <= ticket.lane <= len(packet.targets)
            or ticket.stopped is not None
            or (
                ticket.lane == 1
                and (
                    self.phase != "strategy"
                    or (ticket.ticket, ticket.binding) != (grant.ticket, grant.head)
                )
            )
            or (ticket.lane != 1 and ticket.ticket == grant.ticket)
            or (source.prior == ticket.binding) != (self.phase == "collection")
            or not ticket.opens
            <= self.first
            <= source.checked
            <= self.observed
            < self.until
            <= min(
                grant.expires,
                ticket.deadline,
                self.first + timedelta(seconds=packet.acquisition_seconds),
            )
        ):
            raise PermissionError("Wrong source authority, position or deadline.")
        return dict(
            who=grant.owner,
            study=packet.order.rules.study,
            seal=grant.seal,
            release=grant.release,
            task=ticket.ticket,
            bound=ticket.binding,
            prior=source.prior,
            opened=ticket.opens,
            deadline=ticket.deadline,
            first=self.first,
            sample=packet.targets[ticket.lane - 1].sample,
            lane=ticket.lane,
            kind=self.phase,
            rights=grant.rights,
            checked=source.checked,
            scope=source.scope,
            receipt=source.receipt,
            review=source.review,
            proof=source.proof,
            inventory=self.projections,
            request=self.request,
            until=self.until,
            observed=self.observed,
        )


def inspect(
    reader: Connection, packet: Registration, review: Review, actor: Hash
) -> bool:
    """Require the exact committed proposal. False means no endorsement observed."""
    if reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Read-only verifier required.")
    args = review.parameters(packet)
    link = packet.continuation
    recovery = bool(link and link.lookup_retry and link.lookup_retry.citation_retry)
    available = (
        "NOT EXISTS (SELECT FROM gmi.evaluation_citation_checks WHERE request=:request)"
        if recovery
        else "TRUE"
    )
    proposals = "gmi.evaluation_source_proposals"
    if packet.citation and review.phase == "collection":
        if recovery:
            # Reconciliation retires the original even before a successor exists.
            proposals = EFFECTIVE
            available += """
              AND (y.prior IS NOT NULL OR NOT EXISTS (
                   SELECT FROM gmi.evaluation_citation_successors u
                   WHERE u.prior=z.prior AND NOT EXISTS (
                       SELECT FROM gmi.evaluation_leases l
                       WHERE l.ticket=t.ticket AND l.fence=u.generation
                         AND l.until_at>clock_timestamp())))"""
        args["cited"] = cited_inventory(reader, packet)
        material = ":cited"
        start = f"""z.checked=:first AND w.activated_at<=z.checked
          AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls c
               WHERE c.sample=w.sample AND c.slot<{HISTORY})
          AND NOT EXISTS (SELECT FROM gmi.evaluation_projections d
               WHERE (d.ticket=t.ticket OR d.sample=w.sample) AND d.slot<{HISTORY})"""
    elif review.retained_scope is not None:
        args["cited"] = retained_inventory(
            reader,
            packet,
            review.ticket,
            review.expected.prior,
            review.first,
            rights=review.authority.expected.rights,
            scope=review.retained_scope,
            receipt=review.expected.receipt,
        )
        material = ":cited"
        start = "z.checked=:first AND w.activated_at<=z.checked"
    else:
        material = inventory("w.sample", "z.prior")
        start = f""":first=(SELECT min(c.issued) FROM gmi.evaluation_source_calls c
               WHERE c.sample=w.sample AND (c.slot<{HISTORY})=(z.kind='collection'))"""
    result = reader.execute(
        text(f"""
        SELECT z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,
             ({material}),
             y.request,y.actor,y.approved BETWEEN :observed AND clock_timestamp(),
             y.approved < :until, y.accepted_tx IS DISTINCT FROM z.issued_tx
        FROM {proposals} z
        JOIN gmi.evaluation_tickets t USING(ticket)
        JOIN gmi.evaluation_source_windows w ON w.study=t.study
        LEFT JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
        WHERE t.study=:study AND w.owner_id=:who AND w.sample=:sample
          AND t.lane=:lane AND t.ticket=:task AND t.binding=:bound
          AND t.opens=:opened AND t.deadline=:deadline
          AND {available} AND {start}
          AND z.kind=:kind AND z.prior=:prior AND z.rights=:rights
          AND z.proposed<=:observed AND z.proposed<=clock_timestamp()
          AND z.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        """),
        args,
    ).one_or_none()
    if result is None or tuple(result[:7]) != (
        *review.expected.values(),
        review.projections,
        review.projections,
    ):
        raise PermissionError("Different proposed sources.")
    if result[7] is None:
        return False
    if tuple(result[7:]) != (review.request, actor, True, True, True):
        raise PermissionError("Unrelated or late source approval.")
    return True


def endorse(
    operator: Connection,
    packet: Registration,
    review: Review,
    *,
    observed: datetime,
    audit_until: datetime,
) -> None:
    """Submit once in a distinct transaction. A fresh read is still mandatory."""
    args = review.parameters(packet)
    require_utc(observed)
    require_utc(audit_until)
    if not review.observed <= observed < audit_until <= review.until:
        raise PermissionError("Unrelated approval interval.")
    args.update(observed=observed, until=audit_until)
    if packet.dispatch_retry:
        plan_history(operator, dispatch=True, operator=True)
    accepted = operator.execute(text(_OPERATOR_SQL), args).scalar_one_or_none()
    if accepted is not True:
        raise PermissionError("Source approval unavailable.")
    stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    require_utc(stamp)
    if not observed <= stamp < audit_until:
        raise PermissionError("Expired source observation.")


_OPERATOR_SQL = """
SELECT gmi.study_endorse_sources(
    :who,:study,:seal,:release,:task,:bound,:prior,:kind,:rights,
    :checked,:scope,:receipt,:review,:proof,:inventory,:request)
WHERE clock_timestamp() >= :observed AND clock_timestamp() < :until
"""
_READBACK = text(
    _OPERATOR_SQL
    + """
  AND session_user=current_user AND NOT pg_is_in_recovery()
  AND current_setting('TimeZone')='UTC'
  AND pg_has_role(session_user,'gmi_operator_runtime','USAGE')
  AND encode(sha256(convert_to(session_user::text,'UTF8')),'hex')=:actor
  AND pg_current_xact_id_if_assigned() IS NULL
"""
)


def notify_readback(
    operator: Connection,
    packet: Registration,
    review: Review,
    *,
    verified: datetime,
    actor: Hash,
) -> None:
    """Signal a verified Owner readback once in a new Operator transaction.

    The caller checks the matching receipt, owns the write fence and commits.
    Any uncertain outcome requires separate reconciliation.
    """
    require_utc(verified)
    check_pin(actor)
    args = review.parameters(packet)
    if (
        not packet.seal_retry
        or not packet.dispatch_retry
        or packet.effective_path(2)
        or packet.comparison is None
        or review.phase != "strategy"
        or review.ticket.lane != 2
        or review.retained_scope is None
    ):
        raise PermissionError("Unrelated seal handoff.")
    # The extended seal deadline never extends this approval or its readback.
    cutoff = min(review.until, packet.comparison.until) - timedelta(seconds=7)
    if not review.observed <= verified < cutoff:
        raise PermissionError("Invalid seal readback interval.")
    args.update(kind="strategy_readback", actor=actor, observed=verified, until=cutoff)
    plan_history(operator, dispatch=True, operator=True)
    if operator.execute(_READBACK, args).scalar_one_or_none() is not True:
        raise PermissionError("Seal readback unavailable.")
    stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    require_utc(stamp)
    if not verified <= stamp < cutoff:
        raise PermissionError("Insufficient seal readback margin.")
