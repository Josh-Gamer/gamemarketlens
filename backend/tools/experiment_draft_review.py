"""Independent pre-arm custody review, followed by one limited operator call.

The verifier supplies a reconstructed draft and individually reviewed links
and use decisions. Never infer a link from a title, a source match or a model
self-assessment. The approved pin is held separately from the worker.
No connection, role change, transaction commit, retry or external transport.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    Collection,
    StrategyCustody,
    common_key,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    RetainedDraft,
    after_root,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    control_answer as _answer,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_reference_inventory import Schedule
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_common_review import Authority, Verified, evidence_key_rows
from tools.experiment_reference_operator import Evidence


@dataclass(frozen=True, repr=False)
class Placement:
    """Independent review of one exact upstream, no bodies in the decision."""

    authority: Evidence
    ticket: Ticket
    head: Hash
    sources: Hash
    collection: Hash
    strategy: Hash
    common: Hash
    links: tuple[Link, ...]
    evidence: tuple[EvidenceUse, ...]

    @classmethod
    def reviewed(
        cls,
        authority: Evidence,
        ticket: Ticket,
        need: Need,
        sources: Hash,
        subject: Collection,
        comparison: StrategyCustody,
        result: Verified,
        evidence: tuple[EvidenceUse, ...],
        *,
        expected: Hash,
        current: Callable[[], Authority],
        clock: Callable[[], datetime],
    ) -> Placement:
        data = need.source
        pin = result.authority
        if (
            not isinstance(data, Prepared)
            or need.kind != "inventory"
            or current() != pin
            or expected != result.key
            or pin.ticket != digest(ticket.model_dump(mode="json"))
            or pin.head != need.head
            or pin.draft != data.packet["edition_sha256"]
            or pin.rights != evidence_key_rows(evidence)
            or result.automatic + result.personal != len(result.links)
            or result.common != common_key(data, result.links)
            or current() != pin
            or not ticket.opens <= clock() < pin.until <= ticket.deadline
            or not result.audit
        ):
            raise PermissionError("Wrong independent verification.")
        return cls(
            authority,
            ticket,
            need.head,
            sources,
            subject.key,
            comparison.key,
            result.common,
            result.links,
            evidence,
        )

    def evaluate(
        self,
        packet: Registration,
        journal: Journal,
        need: Need,
        *,
        sources: Hash,
        subject: Collection,
        comparison: StrategyCustody,
        origin: Registration | None,
        paid: tuple[Answer, Answer] | None,
        policy: ResearchCostPolicy,
        at: datetime,
        settled_draft: RetainedDraft | None = None,
    ) -> Receipt:
        require_utc(at)
        self.authority.check(packet)
        self.authority.fields()
        pin = self.authority.expected
        t = self.ticket
        t.schedule(packet.order)
        references = t.references(packet)
        data = need.source
        if (
            not isinstance(data, Prepared)
            or need.kind != "inventory"
            or journal.ticket != t
            or t.lane not in (1, 2)
            or t.lane > len(packet.targets)
            or t.stopped is not None
            or t.lane == 1
            and (t.ticket, t.binding) != (pin.ticket, pin.head)
            or t.lane == 2
            and t.ticket in (pin.ticket, pin.origin)
            or not t.opens <= at < min(t.deadline, pin.expires)
            or not self.head == journal.head == need.head
            or journal.position != 3
            or journal.references != references
            or len(journal.checkpoints) != 2
            or (len(references) == 3) != (settled_draft is not None)
            or any(step.state != "done" for step in journal.steps)
            or self.sources != sources
            or not self.links
            or not self.evidence
            or any(e.revoked for e in self.evidence)
            or tuple(link.unit_id for link in self.links)
            != tuple(item["unit_id"] for item in data.packet["units"])
            or self.common != common_key(data, self.links)
        ):
            raise PermissionError("Not the reviewed shared draft.")
        root, strategy = journal.checkpoints
        sample = packet.targets[t.lane - 1]
        if (
            root.kind != "collection"
            or strategy.kind != "strategy"
            or journal.inventory_start(packet) > at
            or settled_draft is None
            and journal.steps[-1].ledger.sample != sample.sample
            or settled_draft is not None
            and (
                not packet.continuation
                or not packet.continuation.draft
                or sources != packet.continuation.draft.trace
            )
        ):
            raise PermissionError("Unconfirmed third answer.")
        # Reuse only the authorized in-memory pair or the actual matching
        # ledger rows. Recompute the complete draft, not just the new pin.
        link = None
        if references and t.lane == 2:
            # A paid comparison references two answers, not the first lane's
            # Destination. after_root replays their requests and checks the
            # response identities against the reviewed draft's lineage.
            prefix = packet.comparison
            if (
                origin is not None
                or prefix is None
                or paid is None
                or prefix.operations != references
                or tuple(digest(answer.value) for answer in paid) != prefix.outputs
                or not prefix.completed < t.opens <= at < prefix.until
            ):
                raise PermissionError("Different paid comparison controls.")
            pair = paid
        elif references:
            if origin is None or paid is None:
                raise PermissionError("Missing reviewed original.")
            link = Destination(origin, packet, self.collection, packet.seal)
            pair = paid
        else:
            if origin is not None or paid is not None:
                raise PermissionError("Unexpected historical pair.")
            pair = (_answer(journal.steps[0]), _answer(journal.steps[1]))
        if settled_draft is None:
            _answer(journal.steps[-1])
        if (
            after_root(
                packet,
                journal,
                subject,
                comparison,
                pair,
                policy,
                synthetic=link is None and policy.synthetic,
                destination=link,
                settled_draft=settled_draft,
            )
            != need
        ):
            raise PermissionError("Wrong shared answer lineage.")
        rights = packet.order.selections[t.lane - 1].evidence_rights
        units, _ = inv.questions(data.compile(self.links), data)
        vote = inv.Approval(
            version="evidence-inventory-v1",
            policy=inv.POLICY,
            batch=packet.scope,
            rights=rights,
            collection=self.collection,
            strategy=self.strategy,
            common=self.common,
            head=self.head,
            denominator=inv.denominator(units),
            links=self.links,
            evidence=self.evidence,
        )
        schedule = Schedule.capture(pin, vote, pin.expires, sources=sources)
        if link is not None:
            mark = inv.LinkedInventory(link, subject, comparison, t).freeze(
                need, vote, expected=vote.key, at=at
            )
        else:
            if (
                origin is not None
                or subject.study != packet.order.rules.study
                or subject.sample != sample.sample
                or subject.owner != packet.order.owner
                or not t.opens <= comparison.at <= at
                or subject.generated > comparison.at
                or (packet.citation is None and subject.generated < t.opens)
                or (
                    (item := packet.citation) is not None
                    and (
                        t.lane != 2
                        or subject.generated != item.cutoff
                        or root.evidence != item.proof
                        or root.prior != t.binding
                        or not item.checked < t.opens <= root.recorded <= comparison.at
                        or at >= item.until
                    )
                )
            ):
                raise PermissionError("Wrong fresh subject or provenance.")
            mark = inv._freeze(
                need,
                subject,
                comparison,
                vote,
                expected=vote.key,
                batch=packet.scope,
                at=at,
                deadline=pin.expires,
                linked=True,
            )
        review = Review(
            version="paired-placement-review-v1",
            policy=inv.POLICY,
            batch=packet.scope,
            sample=sample.key,
            head=self.head,
            upstream=digest(
                [
                    "cited-draft-v1",
                    packet.seal,
                    root.evidence,
                    strategy.evidence,
                    self.head,
                ]
            ),
            links=self.links,
        )
        saved = Receipt(
            version="paired-reviewed-inventory-v2",
            registration=packet.seal,
            ticket=t.ticket,
            root=root.evidence,
            review=review,
            approval=vote.key,
            frozen=at,
            proof=mark.proof,
            checksum=sha256(mark.payload).hexdigest(),
            schedule=schedule,
        )
        if (
            schedule.rebuild(
                need,
                self.links,
                pin,
                batch=packet.scope,
                rights=rights,
                expected=vote.key,
                receipt=saved,
                linked=True,
                inherited=settled_draft is not None,
            )
            != vote
        ):
            raise PermissionError("The service could not reproduce the inventory.")
        return saved


@dataclass(frozen=True, repr=False)
class Endorsement:
    authority: Evidence
    ticket: Ticket
    request: UUID
    receipt: Receipt
    until: datetime

    @property
    def key(self) -> Hash:
        return digest(
            [
                "review-before-arms-v1",
                self.authority.approval,
                str(self.authority.trial),
                self.ticket.model_dump(mode="json"),
                str(self.request),
                sha256(self.receipt.model_dump_json().encode()).hexdigest(),
                self.until.isoformat(),
            ]
        )

    def parameters(self, packet: Registration, approved: Hash) -> dict[str, object]:
        self.authority.check(packet)
        self.authority.fields()
        t, grant, item = self.ticket, self.authority.expected, self.receipt
        t.schedule(packet.order)
        t.references(packet)
        require_utc(self.until)
        raw = item.model_dump_json().encode()
        pin = sha256(raw).hexdigest()
        if (
            not self.request.int
            or self.request
            in (grant.request, grant.ticket, grant.origin, t.ticket, *grant.operations)
            or self.key != approved
            or t.lane not in (1, 2)
            or t.lane > len(packet.targets)
            or t.stopped is not None
            or (t.lane == 1 and (t.ticket, t.binding) != (grant.ticket, grant.head))
            or (t.lane == 2 and t.ticket in (grant.ticket, grant.origin))
            or Receipt.read(raw, pin) != item
            or item.ticket != t.ticket
            or item.registration != packet.seal
            or item.schedule is None
            or item.schedule.decision != grant.key
            or item.review.policy != inv.POLICY
            or item.review.batch != packet.scope
            or item.review.sample != packet.targets[t.lane - 1].key
            or not t.opens <= item.frozen < self.until <= min(grant.expires, t.deadline)
        ):
            raise PermissionError("Different approval, packet or review period.")
        return dict(
            request=self.request,
            who=grant.owner,
            study=packet.order.rules.study,
            seal=grant.seal,
            release=grant.release,
            task=t.ticket,
            bound=t.binding,
            opened=t.opens,
            deadline=t.deadline,
            lane=t.lane,
            prior=item.review.head,
            pin=pin,
            observed=item.frozen,
            until=self.until,
        )


def inspect(
    reader: Connection,
    packet: Registration,
    review: Endorsement,
    *,
    approved: Hash,
    actor: Hash,
) -> bool:
    """Read metadata only. Absence never authorizes a replay."""
    if reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Read-only verifier required.")
    args = review.parameters(packet, approved)
    # Older catalogs do not contain the retained-draft relation.
    predicate = "e.kind='response' AND e.position=3"
    if len(review.ticket.references(packet)) == 3:
        predicate = """
            t.lane=1 AND e.seq=2 AND e.kind='strategy' AND e.position=2
            AND EXISTS (SELECT FROM gmi.evaluation_drafts d WHERE d.ticket=t.ticket)
            AND NOT EXISTS (SELECT FROM gmi.evaluation_positions x
                WHERE x.ticket=t.ticket)
        """
    row = reader.execute(
        text(f"""
        SELECT t.opens,t.deadline,a.ticket,a.request,a.prior,
               a.proof,a.checksum,a.pin,a.actor,
               encode(sha256(a.document),'hex')=a.pin,
               a.approved>=:observed AND a.approved<:until
                 AND a.approved<=clock_timestamp(),
               t.stopped IS NULL AND p.withdrawn IS NULL
                 AND t.opens<=clock_timestamp() AND clock_timestamp()<t.deadline
                 AND EXISTS (SELECT FROM gmi.evaluation_entries e
                     WHERE e.ticket=t.ticket AND e.head=:prior
                       AND e.recorded<=:observed
                       AND ({predicate})
                       AND NOT EXISTS (SELECT FROM gmi.evaluation_entries z
                           WHERE z.ticket=t.ticket AND z.prior=e.head))
        FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_plans p ON p.study=t.study
        LEFT JOIN gmi.evaluation_attestations a ON
            a.ticket=t.ticket OR a.request=:request OR a.prior=:prior OR a.pin=:pin
        WHERE t.ticket=:task AND t.study=:study AND t.binding=:bound AND t.lane=:lane
          AND p.owner_id=:who AND p.seal=:seal
        """),
        args,
    ).one_or_none()
    if row is None or tuple(row[:2]) != (args["opened"], args["deadline"]):
        raise PermissionError("Unverified ticket bounds.")
    if row[2] is None:
        if row[-1] is not True:
            raise PermissionError("Inactive or superseded draft.")
        return False
    if tuple(row[2:-1]) != (
        review.ticket.ticket,
        review.request,
        review.receipt.review.head,
        review.receipt.proof,
        review.receipt.checksum,
        args["pin"],
        actor,
        True,
        True,
    ):
        raise PermissionError("Different committed inventory.")
    return True


def endorse(
    operator: Connection,
    packet: Registration,
    review: Endorsement,
    *,
    approved: Hash,
    observed: datetime,
    audit_until: datetime,
) -> None:
    """Single operator transaction. Require a separate read before continuing."""
    args = review.parameters(packet, approved)
    require_utc(observed)
    require_utc(audit_until)
    if not review.receipt.frozen <= observed < audit_until <= review.until:
        raise PermissionError("Expired approval observation.")
    args.update(
        document=review.receipt.model_dump_json().encode(),
        observed=observed,
        until=audit_until,
    )
    accepted = operator.execute(
        text("""
        SELECT gmi.study_endorse(
            :request,:who,:study,:seal,:release,:task,:bound,:prior,:pin,:document)
        WHERE clock_timestamp()>=:observed AND clock_timestamp()<:until
        """),
        args,
    ).scalar_one_or_none()
    if accepted is not True:
        raise PermissionError("Inventory endorsement not confirmed.")
    stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    require_utc(stamp)
    if not observed <= stamp < audit_until:
        raise PermissionError("Expired before inventory commit.")
