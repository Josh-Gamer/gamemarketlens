"""SC154. Reconcile one expired, unsigned, no-send collection in its own window.

Use CitationRecovery as Claim.source. The independent Observation must cover
its key, including a verified internal incident and the original generation.
Only Claim.settle owns the journal, role-bound sessions, commit and readback.
Keep the metadata unchanged across restarts. An arm is never an endorsement.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import ClassVar, Literal
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.strategy_contract import Hash
from tools import experiment_source_review as sources
from tools.database_plan import checksum
from tools.experiment_reference_operator import Evidence

type Reason = Literal["connection", "handoff", "timeout", "process"]
type Status = Literal["expired", "armed", "proposed", "endorsed"]

# Read the immutable original, even while the effective proposal is absent.
# The Operator repeats the eligibility checks under the ticket and admission
# locks. A conflicting live decision is never evidence of an absent write.
_AUDIT = text("""
SELECT z.checked,z.scope,z.receipt,z.review,z.proof,z.inventory,
       l.fence,l.until_at,v.request,v.generation,v.reason,v.evidence,v.actor,v.verified,
       s.generation,s.checked,s.proposed,clock_timestamp()
FROM gmi.evaluation_plans p
JOIN gmi.evaluation_packets k ON k.study=p.study
    AND encode(sha256(k.packet),'hex')=p.seal
JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.owner_id=p.owner_id
    AND r.trial_id=p.trial_id AND r.stopped IS NULL AND r.approval=:approval
JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.ticket=:task AND t.lane=2
    AND t.binding=:bound AND t.opens=:opened AND t.deadline=:deadline
    AND t.stopped IS NULL
JOIN gmi.evaluation_source_windows w ON w.study=p.study AND w.sample=r.samples[2]
    AND w.owner_id=p.owner_id AND w.trial_id=p.trial_id AND w.approval=r.approval
    AND w.sample=:sample AND w.target=:target AND w.deadline=t.deadline
    AND w.activated_at BETWEEN t.opens AND :checked AND w.stopped_at IS NULL
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.owner_user_id=p.owner_id
    AND q.state='ready' AND q.kind='experiment' AND q.deadline=t.deadline
JOIN gmi.evaluation_leases l ON l.ticket=t.ticket
JOIN gmi.evaluation_source_proposals z ON z.ticket=t.ticket AND z.kind='collection'
    AND z.prior=t.binding AND z.rights=:rights AND z.checked=:checked
    AND z.proposed<:expired
    AND z.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
LEFT JOIN gmi.evaluation_citation_checks v ON v.prior=z.prior
LEFT JOIN gmi.evaluation_citation_successors s ON s.prior=z.prior
WHERE p.study=:study AND p.owner_id=:who AND p.trial_id=:trial AND p.seal=:seal
  AND p.scope=:scope AND p.deadline>=t.deadline AND p.withdrawn IS NULL
  AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=:release
  AND current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND session_user=current_user AND NOT pg_is_in_recovery()
  AND encode(sha256(convert_to(session_user::text,'UTF8')),'hex')<>:actor
  AND (v.prior IS NULL OR (v.verified_tx<>z.issued_tx AND v.generation=:epoch
      AND v.reason=:reason AND v.evidence=:evidence))
  AND (s.prior IS NULL OR s.issued_tx<>v.verified_tx)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_citation_checks
                  WHERE request=:request AND prior<>z.prior)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements
                  WHERE prior=z.prior OR request=:request)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=w.sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=w.sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_projections
                  WHERE ticket=t.ticket OR sample=w.sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations WHERE ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks WHERE ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=t.ticket)
  AND NOT EXISTS (SELECT FROM pg_catalog.pg_locks
                  WHERE locktype='advisory' AND classid=18413
                    AND objid=14 AND objsubid=2
                    AND database=(SELECT oid FROM pg_catalog.pg_database
                                  WHERE datname=current_database()))
""")

_ARM = text("""
SELECT gmi.study_recover_citation(:who,:study,:seal,:release,:task,:bound,:rights,
    :checked,:epoch,:reason,:evidence,:request)
WHERE clock_timestamp()>=:observed AND clock_timestamp()<:until
""")


@dataclass(frozen=True, repr=False)
class CitationRecovery:
    """Content-free fields from the reviewed plan, never from a client request."""

    authority: Evidence
    ticket: Ticket
    checked: datetime
    generation: int
    reason: Reason
    evidence: Hash
    request: UUID
    observed: datetime
    until: datetime
    phase: ClassVar[str] = "citation-recovery"

    @property
    def key(self) -> Hash:
        return digest(
            [
                "citation-recovery-v1",
                self.authority.approval,
                str(self.authority.trial),
                self.ticket.model_dump(mode="json"),
                self.checked.isoformat(),
                self.generation,
                self.reason,
                self.evidence,
                str(self.request),
                self.observed.isoformat(),
                self.until.isoformat(),
            ]
        )

    def parameters(self, packet: Registration) -> dict[str, object]:
        self.authority.check(packet)
        self.authority.fields()
        pin, ticket = self.authority.expected, self.ticket
        ticket.schedule(packet.order)
        ticket.references(packet)
        sources.cited_proposal(packet, ticket, self.checked)
        require_utc(self.observed)
        require_utc(self.until)
        link = packet.continuation
        retry = link.lookup_retry if link else None
        remaining = () if packet.dispatch_retry is not None else (54, 55, 56, 57)
        if (
            retry is None
            or retry.citation_retry is None
            or packet.comparison is None
            or packet.effective_path(2) != remaining
            or type(self.generation) is not int
            or not 0 < self.generation < 2**63 - 1
            or type(self.reason) is not str
            or self.reason not in ("connection", "handoff", "timeout", "process")
            or type(self.evidence) is not str
            or not checksum(self.evidence)
            or self.evidence in retry.pins
            or (item := packet.citation) is None
            or self.evidence in item.model_dump().values()
            or self.evidence in item.checksums
            or type(self.request) is not UUID
            or not self.request.int
            or self.request in retry.identities
            or self.request
            in (ticket.ticket, pin.request, pin.ticket, pin.origin, *pin.operations)
            or not self.checked + timedelta(seconds=packet.acquisition_seconds)
            <= self.observed
            < self.until
            <= min(ticket.deadline, pin.expires)
        ):
            raise PermissionError("Unverified internal citation failure.")
        return dict(
            who=pin.owner,
            study=packet.order.rules.study,
            seal=pin.seal,
            release=pin.release,
            task=ticket.ticket,
            bound=ticket.binding,
            rights=pin.rights,
            checked=self.checked,
            epoch=self.generation,
            reason=self.reason,
            evidence=self.evidence,
            request=self.request,
        )

    def status(
        self,
        reader: Connection,
        packet: Registration,
        actor: Hash,
        *,
        signed: sources.Review | None = None,
    ) -> Status:
        """Inspect within the independently verified Owner snapshot.

        For a lost signing receipt the host must also check the original
        Claim journal. Never submit another signature here.
        """
        args = self.parameters(packet)
        if signed is not None:
            if (
                signed.authority != self.authority
                or signed.ticket != self.ticket
                or signed.phase != "collection"
                or signed.request == self.request
                or not sources.inspect(reader, packet, signed, actor)
            ):
                raise PermissionError("Unconfirmed citation endorsement.")
            return "endorsed"
        item = packet.citation
        if item is None or sources.cited_inventory(reader, packet) != item.inventory:
            raise PermissionError("Unverified retained inventory.")
        target = packet.targets[1]
        args.update(
            actor=actor,
            scope=packet.scope,
            approval=packet.order.approval,
            trial=packet.trial,
            opened=self.ticket.opens,
            deadline=self.ticket.deadline,
            expired=self.checked + timedelta(seconds=packet.acquisition_seconds),
            sample=target.sample,
            target=target.key,
        )
        row = reader.execute(_AUDIT, args).one_or_none()
        expected = sources.cited_proposal(packet, self.ticket, self.checked)
        if row is None or tuple(row[:6]) != (*expected.values(), item.inventory):
            raise PermissionError("Unconfirmed citation or competing operation.")
        epoch, lease = row[6:8]
        verified, successor, checked, proposed, now = row[13:]
        require_utc(now)
        require_utc(lease)
        if not self.observed <= now < self.ticket.deadline:
            raise PermissionError("Inactive citation window.")
        if successor is None and (
            epoch != self.generation or lease > self.observed or checked or proposed
        ):
            raise PermissionError("Unreleased or changed citation lease.")
        if verified is None:
            if any(x is not None for x in row[8:17]) or now >= self.until:
                raise PermissionError("Ambiguous or expired recovery decision.")
            return "expired"
        require_utc(verified)
        if (
            tuple(row[8:13])
            != (self.request, self.generation, self.reason, self.evidence, actor)
            or not self.observed <= verified <= now
            or verified >= self.until
        ):
            raise PermissionError("Conflicting citation recovery.")
        if successor is None:
            return "armed"
        require_utc(checked)
        require_utc(proposed)
        if not (
            self.generation < successor == epoch
            and verified <= checked <= proposed <= now
            and proposed
            < min(lease, checked + timedelta(seconds=packet.acquisition_seconds))
        ):
            raise PermissionError("Unconfirmed successor proposal.")
        return "proposed"

    def inspect(self, reader: Connection, packet: Registration, actor: Hash) -> bool:
        """Only a matching committed arm can satisfy this Claim's readback."""
        return self.status(reader, packet, actor) in ("armed", "proposed")

    def endorse(
        self,
        operator: Connection,
        packet: Registration,
        *,
        observed: datetime,
        audit_until: datetime,
    ) -> None:
        """The Claim's fenced Operator step. No endorsement or worker action."""
        args = self.parameters(packet)
        require_utc(observed)
        require_utc(audit_until)
        if not self.observed <= observed < audit_until <= self.until:
            raise PermissionError("Expired citation recovery observation.")
        args.update(observed=observed, until=audit_until)
        if operator.execute(_ARM, args).scalar_one_or_none() is not True:
            raise PermissionError("Unconfirmed citation recovery.")
        stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        require_utc(stamp)
        if not observed <= stamp < audit_until:
            raise PermissionError("Expired recovery before commit.")
