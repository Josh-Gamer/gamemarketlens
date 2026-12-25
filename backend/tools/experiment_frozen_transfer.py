"""Reconstruct only the approved non-text links of a closed comparison.

The frozen confirmation binds this record before the new window. The execution
service must still reproduce its own exact inventory and both input digests.
"""

from datetime import datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import BeforeArms
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_reference_inventory import Schedule
from game_market_intel.services.experiment_witness import Receipt
from tools.experiment_draft_review import Endorsement
from tools.experiment_inventory_transfer import BoundUses
from tools.experiment_reference_operator import Evidence


class Basis(Frozen):
    """Only decision links, scoring identifiers, digests and their original times."""

    receipt: Receipt
    prior: BeforeArms
    excluded: Hash
    inherited: Hash

    def original(self) -> Rubric:
        # Criteria are fixed application constants, not model or source text.
        criteria = {
            digest(item): item
            for item in (
                inv.FACT,
                inv.PRICE,
                inv.PLAYER,
                inv.FEEDBACK,
                inv.TENSION,
                *(text for _, text in inv.QUESTIONS),
            )
        }
        old = self.receipt
        schedule = old.schedule
        if (
            not schedule
            or old.inherited_from is not None
            or old.review.policy != inv.POLICY
            or old.review.batch != self.prior.batch
            or self.prior.at != old.frozen
            or schedule.collection != self.prior.collection
            or schedule.strategy != self.prior.strategy
            or any(u.criterion not in criteria for u in self.prior.inventory)
        ):
            raise PermissionError("Unknown scoring policy or comparison parent.")
        rubric = Rubric(
            prior=self.prior,
            links=old.review.links,
            criteria=tuple(criteria[u.criterion] for u in self.prior.inventory),
            inherited=self.inherited,
            excluded_inventory=self.excluded,
        )
        if rubric.key != old.proof or sha256(rubric.pack()).hexdigest() != old.checksum:
            raise PermissionError("Changed scoring inventory.")
        return rubric

    def rebind(
        self,
        packet: Registration,
        authority: Evidence,
        ticket: Ticket,
        marks: tuple[Entry, Entry],
        renewed: BoundUses,
        *,
        request: UUID,
        observed: datetime,
        until: datetime,
    ) -> Endorsement:
        authority.check(packet)
        authority.fields()
        ticket.schedule(packet.order)
        require_utc(observed)
        require_utc(until)
        pin, third, order = packet.frozen, packet.third, packet.order
        old, terms = self.receipt, self.receipt.schedule
        rubric = self.original()
        issued = authority.expected
        worker = marks[0].worker
        if (
            not pin
            or not third
            or not terms
            or not worker
            or old.registration != pin.seal
            or old.ticket != pin.ticket
            or old.root != third.root
            or old.proof != pin.inventory
            or old.review.batch == packet.scope
            or sha256(old.model_dump_json().encode()).hexdigest() != pin.signature
            or terms.collection != pin.collection
            or terms.strategy != pin.strategy
            or terms.sources != third.receipt
            or terms.decision == issued.key
            or renewed.signed != pin.signature
            or renewed.seal != packet.seal
            or renewed.decision != issued.key
            or renewed.ticket != ticket.ticket
            or ticket.ticket in pin.identities
            or request in pin.identities
            or ticket.stopped is not None
            or not pin.withdrawn <= order.opens <= ticket.opens
            or not ticket.opens <= observed < until <= ticket.deadline
            or marks[1].head != ticket.comparison_head(packet, worker)
        ):
            raise PermissionError("Unrelated comparison endorsement.")
        first, second = marks
        for entry in marks:
            entry.check()
            if entry.ticket != ticket.ticket or entry.generation != 1:
                raise PermissionError("Different comparison marks.")
        if (
            not ticket.opens <= first.recorded <= second.recorded <= observed
            or second.prior != first.head
            or first.prior != ticket.binding
            or first.evidence != third.root
            or second.evidence != third.strategy_proof
            or first.worker != second.worker
        ):
            raise PermissionError("Different sealed prefix.")
        grants = renewed.items
        prior = rubric.prior
        before = {e.license_sha256 for e in prior.evidence}
        after = {e.license_sha256 for e in grants}
        if (
            len(grants) != len(prior.evidence)
            or len(after) != len(grants)
            or before & after
        ):
            raise PermissionError("Missing independent new grants.")
        for source, grant in zip(prior.evidence, grants, strict=True):
            grant.check(order.closes)
            if (
                source.model_copy(
                    update=dict(
                        license_sha256=grant.license_sha256,
                        valid_until=grant.valid_until,
                    )
                )
                != grant
            ):
                raise PermissionError("Changed item or rights.")
        tip = second.head
        approval = inv.Approval(
            version="evidence-inventory-v1",
            policy=inv.POLICY,
            batch=packet.scope,
            rights=order.selections[1].evidence_rights,
            collection=pin.collection,
            strategy=pin.strategy,
            common=prior.common,
            head=tip,
            denominator=inv.denominator(prior.inventory),
            links=rubric.links,
            evidence=grants,
        )
        rebased = rubric.model_copy(
            update=dict(
                prior=prior.model_copy(
                    update=dict(
                        batch=packet.scope,
                        at=observed,
                        deadline=order.closes,
                        evidence=grants,
                    )
                )
            )
        )
        review = old.review.model_copy(
            update=dict(
                batch=packet.scope,
                sample=packet.targets[1].key,
                head=tip,
                upstream=digest(
                    [
                        "cited-draft-v1",
                        packet.seal,
                        third.root,
                        third.strategy_proof,
                        tip,
                    ]
                ),
            )
        )
        receipt = Receipt(
            version=old.version,
            registration=packet.seal,
            ticket=ticket.ticket,
            inherited_from=pin.signature,
            root=third.root,
            review=review,
            approval=approval.key,
            frozen=observed,
            proof=rebased.key,
            checksum=sha256(rebased.pack()).hexdigest(),
            schedule=Schedule.capture(
                issued, approval, order.closes, sources=third.receipt
            ),
        )
        endorsement = Endorsement(authority, ticket, request, receipt, until)
        endorsement.parameters(packet, endorsement.key)
        return endorsement
