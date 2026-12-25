"""SC161 second-lane renewal from independently verified non-text evidence.

The reader supplies current permissions, the reconciled SC160 ledger pin and
the original decision. Previewing a digest grants no access. Recheck it on
the live second ticket before reusing the signed evidence inventory.
"""

from datetime import datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_continuation import Use
from game_market_intel.services.experiment_permissions import License, Terms
from game_market_intel.services.experiment_reference_inventory import Schedule
from tools.experiment_comparison_review import comparison_authority, third_authority
from tools.experiment_frozen_transfer import Basis
from tools.experiment_inventory_transfer import BoundUses
from tools.experiment_reference_operator import Evidence
from tools.experiment_source_timing import check_pin


def _original(pin: FrozenTransfer, basis: Basis, old: Registration) -> None:
    third = old.third
    receipt = basis.receipt
    schedule = receipt.schedule
    prior = basis.original().prior
    if (
        old.frozen is not None
        or not third
        or len(old.targets) != 2
        or not schedule
        or old.seal != pin.seal
        or old.order.rules.study != pin.study
        or old.targets[1].sample != pin.sample
        or receipt.registration != pin.seal
        or receipt.ticket != pin.ticket
        or receipt.proof != pin.inventory
        or sha256(receipt.model_dump_json().encode()).hexdigest() != pin.signature
        or receipt.review.sample != old.targets[1].key
        or prior.batch != old.scope
        or prior.deadline != old.order.closes
        or not old.order.opens <= prior.at < pin.completed < prior.deadline
        or receipt.root != third.root
        or schedule.sources != third.receipt
        or prior.collection != pin.collection
        or prior.strategy != pin.strategy
    ):
        raise PermissionError("Different signed comparison inventory.")
    vote = inv.Approval(
        version="evidence-inventory-v1",
        policy=inv.POLICY,
        batch=prior.batch,
        rights=old.order.selections[1].evidence_rights,
        collection=prior.collection,
        strategy=prior.strategy,
        common=prior.common,
        head=receipt.review.head,
        denominator=inv.denominator(prior.inventory),
        links=receipt.review.links,
        evidence=prior.evidence,
    )
    if (
        vote.key != receipt.approval
        or Schedule._capture(schedule.decision, vote, prior.deadline, third.receipt)
        != schedule
    ):
        raise PermissionError("Unverified historical evidence grants.")


def _uses(
    pin: FrozenTransfer,
    old: Registration,
    packet: Registration,
    uses: tuple[Use, ...],
) -> tuple[Hash, Hash]:
    """Recompute the two independent grants before binding controls 4–7."""
    pair, third = old.comparison, old.third
    start, stop = packet.order.opens, packet.order.closes
    if (
        pair is None
        or third is None
        or type(uses) is not tuple
        or len(uses) != 9
        or any(type(row) is not Use for row in uses)
        or len({row.permission for row in uses}) != 9
        or digest([pair.prior_seal, pair.head, [u.original for u in uses[:2]]])
        != pair.ledger
        or (uses[2].original, uses[3].original) != pair.checksums
    ):
        raise PermissionError("Unrelated retained comparison permissions.")
    for slot, row in enumerate(uses[5:], 4):
        check_pin(row.permission)
        for stamp in (row.valid_from, row.right_end, row.retention_end):
            require_utc(stamp)
        if (
            Use.model_validate(row.model_dump(warnings="error")) != row
            or (row.kind, row.position, row.original)
            != ("settled", slot, pin.controls[slot - 4])
            or row.withdrawn
            or row.valid_from > start
            or min(row.right_end, row.retention_end) <= stop
        ):
            raise PermissionError("Expired or mismatched control permission.")
    first = comparison_authority(
        prior_seal=pair.prior_seal,
        head=pair.head,
        inspection=pair.check,
        opens=start,
        until=stop,
        uses=uses[:4],
    )
    last = third_authority(
        prior_seal=third.prior_seal,
        head=third.head,
        ledger=third.ledger,
        opens=start,
        until=stop,
        use=uses[4],
    )
    if packet.frozen is not None:
        current, settled = packet.comparison, packet.third
        if (
            current is None
            or settled is None
            or first == pair.authority
            or last == third.authority
            or current != pair.model_copy(update={"authority": first, "until": stop})
            or settled != third.model_copy(update={"authority": last})
        ):
            raise PermissionError("Changed prior settlement or new scope.")
    return first, last


def _verify(
    pin: FrozenTransfer,
    basis: Basis,
    previous: Registration,
    packet: Registration,
    ticket: UUID,
    terms: Terms,
    licenses: tuple[License, License],
    uses: tuple[Use, ...],
    synthetic: bool,
) -> tuple[Hash, datetime]:
    packet.pack()
    _original(pin, basis, previous)
    order = packet.order
    old, new = licenses
    if (
        type(synthetic) is not bool
        or len(packet.targets) != 2
        or not ticket.int
        or {ticket, order.rules.study, packet.targets[1].sample} & pin.identities
        or ticket in (order.rules.study, order.owner, packet.trial)
        or ticket in packet.budget.samples
        or packet.trial != previous.trial
        or order.owner != previous.order.owner
        or pin.withdrawn > order.opens
        or old.key == new.key
        or old.purposes != new.purposes
        or packet.targets[1].model_dump(exclude={"sample", "notice"})
        != previous.targets[1].model_dump(exclude={"sample", "notice"})
    ):
        raise PermissionError("Wrong second-lane target or new use.")
    rights = tuple(
        terms.bind(
            license,
            plan.targets[1],
            plan.order,
            trial=plan.trial,
            expected_order=plan.scope,
            synthetic=synthetic,
        )
        for plan, license in ((previous, old), (packet, new))
    )
    accepted, issued = rights
    if (
        accepted.uses != issued.uses
        or pin.history_expiry != accepted.history.expires_at
        or any(
            a.model_dump(exclude={"expires_at"}) != b.model_dump(exclude={"expires_at"})
            for a, b in zip(
                (*accepted.grants, accepted.history, accepted.profile),
                (*issued.grants, issued.history, issued.profile),
                strict=True,
            )
        )
    ):
        raise PermissionError("Changed comparison or price rights.")
    first, last = _uses(pin, previous, packet, uses)
    end = terms.citation_end(
        accepted, order.opens, new.valid_until, synthetic=synthetic
    )
    for retention in (
        *(item.retention_until for item in issued.uses),
        issued.history.retention_until,
        issued.profile.retention_until,
    ):
        if retention is not None:
            require_utc(retention)
            end = min(end, retention)
    for row in uses:
        end = min(end, row.right_end, row.retention_end)
    if end <= order.closes:
        raise PermissionError("Insufficient continuing use or retention.")
    # Exclude the result itself and the successor seal that contains it.
    value = digest(
        [
            "frozen-comparison-use-v1",
            pin.model_dump(mode="json", exclude={"authority"}),
            str(ticket),
            packet.scope,
            packet.deployment,
            order.opens.isoformat(),
            order.closes.isoformat(),
            terms.key,
            old.key,
            new.key,
            first,
            last,
            [u.model_dump(mode="json") for u in uses[5:]],
            end.isoformat(),
        ]
    )
    candidate = pin.model_copy(update={"authority": value})
    if FrozenTransfer.model_validate_json(candidate.model_dump_json()) != candidate:
        raise PermissionError("Invalid comparison transfer.")
    if packet.frozen is not None and packet.frozen != candidate:
        raise PermissionError("Changed comparison authority.")
    return value, end


def frozen_authority(
    pin: FrozenTransfer,
    basis: Basis,
    previous: Registration,
    packet: Registration,
    ticket: UUID,
    terms: Terms,
    licenses: tuple[License, License],
    uses: tuple[Use, ...],
    *,
    synthetic: bool = False,
) -> Hash:
    """Preview the digest, ignoring the supplied pin's authority field.

    Use the original four comparison uses, the third answer, then four
    settled controls in order. Each control names its exact receipt hash.
    """
    value, _ = _verify(
        pin, basis, previous, packet, ticket, terms, licenses, uses, synthetic
    )
    return value


def renew(
    pin: FrozenTransfer,
    basis: Basis,
    previous: Registration,
    packet: Registration,
    ticket: Ticket,
    terms: Terms,
    licenses: tuple[License, License],
    uses: tuple[Use, ...],
    *,
    authority: Evidence,
    observed: datetime,
    synthetic: bool = False,
) -> BoundUses:
    """Issue only this second ticket's evidence grants after independent approval."""
    require_utc(observed)
    authority.check(packet)
    authority.fields()
    ticket.schedule(packet.order)
    if (
        packet.frozen != pin
        or Ticket.model_validate_json(ticket.model_dump_json()) != ticket
        or ticket.lane != 2
        or ticket.stopped is not None
        or len(ticket.references(packet)) != 3
        or packet.effective_path(2)
        or not ticket.opens <= observed < ticket.deadline
    ):
        raise PermissionError("Inactive comparison ticket.")
    value, end = _verify(
        pin, basis, previous, packet, ticket.ticket, terms, licenses, uses, synthetic
    )
    if value != pin.authority:
        raise PermissionError("Unapproved frozen comparison use.")
    binding = digest([value, packet.seal, authority.approval, ticket.binding])
    items = []
    for row in basis.prior.evidence:
        grant = digest(
            [
                "frozen-item-v1",
                binding,
                row.key,
                row.record,
                row.license_sha256,
                end.isoformat(),
            ]
        )
        fresh = row.model_copy(update={"license_sha256": grant, "valid_until": end})
        fresh.check(packet.order.closes)
        items.append(fresh)
    return BoundUses(
        pin.signature, packet.seal, authority.approval, ticket.ticket, tuple(items)
    )
