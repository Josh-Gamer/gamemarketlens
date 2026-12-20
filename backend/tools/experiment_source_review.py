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
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_source_review import Phase, Proposal
from game_market_intel.storage.postgresql.evaluation_source_review import inventory
from tools.experiment_reference_operator import Evidence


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
                self.first + timedelta(seconds=ACQUISITION_SECONDS),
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
    result = reader.execute(
        text(f"""
        SELECT z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,
             ({inventory("w.sample", "z.prior")}),
             y.request,y.actor,y.approved BETWEEN :observed AND clock_timestamp(),
             y.approved < :until, y.accepted_tx IS DISTINCT FROM z.issued_tx
        FROM gmi.evaluation_source_proposals z
        JOIN gmi.evaluation_tickets t USING(ticket)
        JOIN gmi.evaluation_source_windows w ON w.study=t.study
        LEFT JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
        WHERE t.study=:study AND w.owner_id=:who AND w.sample=:sample
          AND t.lane=:lane AND t.ticket=:task AND t.binding=:bound
          AND t.opens=:opened AND t.deadline=:deadline
          AND :first=(SELECT min(c.issued) FROM gmi.evaluation_source_calls c
               WHERE c.sample=w.sample AND (c.slot<{HISTORY})=(z.kind='collection'))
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
    accepted = operator.execute(
        text("""
        SELECT gmi.study_endorse_sources(
            :who,:study,:seal,:release,:task,:bound,:prior,:kind,:rights,
            :checked,:scope,:receipt,:review,:proof,:inventory,:request)
        WHERE clock_timestamp() >= :observed AND clock_timestamp() < :until
        """),
        args,
    ).scalar_one_or_none()
    if accepted is not True:
        raise PermissionError("Source approval unavailable.")
    stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    require_utc(stamp)
    if not observed <= stamp < audit_until:
        raise PermissionError("Expired source observation.")
