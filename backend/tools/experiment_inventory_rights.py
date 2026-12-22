"""Reissue finite evidence permissions from a verified continuing source scope.

A prior receipt proves what was accepted then. It never supplies a new right.
The custodian authenticates current source terms and revocation state separately
from the trial ticket, the worker lease and each historical storage limit.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import SourceUseVersion
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.services.experiment_continuation import Current, References
from game_market_intel.services.experiment_permissions import (
    License,
    Permissions,
    Terms,
)
from game_market_intel.services.experiment_reference_rights import Citation
from game_market_intel.services.experiment_retained_sources import _rights
from tools.experiment_inventory_transfer import BoundUses, Signed
from tools.experiment_reference_operator import Evidence


def _horizon(
    terms: Terms,
    accepted: Permissions,
    issued: Permissions,
    originals: References,
    *,
    synthetic: bool,
) -> datetime:
    """Apply the whole licensed intersection to each item, including ITAD."""
    start, deadline = originals.opens, originals.closes
    require_utc(start)
    require_utc(deadline)
    end = terms.citation_end(
        accepted, start, issued.license.valid_until, synthetic=synthetic
    )
    for row in originals.uses:
        for stamp in (row.valid_from, row.right_end, row.retention_end):
            require_utc(stamp)
        if (
            row.withdrawn
            or row.valid_from > start
            or row.purposes != issued.license.purposes
        ):
            raise PermissionError("Unavailable retained use.")
        end = min(end, row.right_end, row.retention_end)
    scopes: tuple[SourceUseVersion | CollectionPermission, ...] = (
        *issued.uses,
        issued.profile,
        issued.history,
    )
    for item in scopes:
        if not (item.storage and item.display and item.export):
            raise PermissionError("Incomplete continuing use.")
        if item.retention_until is not None:
            require_utc(item.retention_until)
            end = min(end, item.retention_until)
    if not start < deadline < end:
        raise PermissionError("Insufficient current use or retention period.")
    return end


def _issue(
    prior: tuple[EvidenceUse, ...],
    old_deadline: datetime,
    current: References,
    end: datetime,
    binding: Hash,
) -> tuple[EvidenceUse, ...]:
    require_utc(old_deadline)
    if not prior or len({e.key for e in prior}) != len(prior):
        raise PermissionError("Empty or duplicate historical items.")
    uses = []
    for row in prior:
        row.check(old_deadline)
        pin = digest(
            [
                "signed-continuing-use-v1",
                binding,
                row.key,
                row.record,
                row.license_sha256,
                end.isoformat(),
            ]
        )
        fresh = row.model_copy(update={"license_sha256": pin, "valid_until": end})
        fresh.check(current.closes)
        uses.append(fresh)
    return tuple(uses)


def renew(
    signed: Signed,
    previous: License,
    successor: License,
    authority: Evidence,
    citation: Citation,
    current: Current,
    *,
    synthetic: bool = False,
) -> BoundUses:
    """For the independent reader only. Cannot renew a lease or sign a task."""
    packet = current.suffix.target
    authority.check(packet)
    authority.fields()
    old, _, decision = signed.verify()
    prior = current.prior
    if (
        signed.review_books != prior.review_books
        or signed.recovery_books != prior.recovery_books
        or signed.recheck_books != prior.recheck_books
    ):
        raise PermissionError("Unrelated signed accounting evidence.")
    if signed.review_books:
        signed.successor(packet, authority)
        signed.review_books.verify(packet, prior.policy, prior.records)
        if signed.recovery_books:
            signed.recovery_books.verify(
                packet, prior.policy, prior.records, signed.review_books
            )
            if signed.recheck_books:
                signed.recheck_books.verify(
                    packet,
                    prior.policy,
                    prior.records,
                    signed.review_books,
                    signed.recovery_books,
                )
    checked = citation.verify(current, synthetic=synthetic)
    source, target = signed.packet.continuation, packet.continuation
    if (
        source is None
        or source.draft is None
        or target is None
        or target.draft != source.draft
        or checked.ticket != authority.expected.ticket
        or checked.key != authority.expected.rights
        or checked.closes != authority.expected.expires
        or checked.opens != packet.order.opens
        or not signed.closed <= checked.opens
        or checked.protocol != signed.packet.order.rules.review_protocol
        or checked.protocol != packet.order.rules.review_protocol
        or checked.cutoff != current.prefix.generated
        or previous.key == successor.key
        or previous.purposes != successor.purposes
    ):
        raise PermissionError("Different signed use or historical scope.")
    accepted, issued = _rights(
        citation.active,
        (previous, successor),
        signed.packet,
        packet,
        synthetic=synthetic,
    )
    end = _horizon(citation.active, accepted, issued, checked, synthetic=synthetic)
    binding = digest(
        [
            signed.pin,
            old.proof,
            decision.key,
            authority.approval,
            citation.active.key,
            previous.key,
            successor.key,
            checked.key,
            packet.seal,
        ]
    )
    return BoundUses(
        signed.pin,
        packet.seal,
        authority.approval,
        authority.expected.ticket,
        _issue(decision.evidence, signed.packet.order.closes, checked, end, binding),
    )
