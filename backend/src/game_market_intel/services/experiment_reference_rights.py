"""Intersect reviewed finite uses with current rights to a completed prefix.

Only a restricted reader can supply the authenticated original license and
terms, current account policy and individual decisions for a new protocol.
The draft is for independent review. It cannot grant access or book costs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_continuation import References, UseScope, check_uses
from .experiment_permissions import License, Terms


@dataclass(frozen=True, repr=False)
class Citation:
    """Fresh custodian data. Never construct from submitted task parameters."""

    owner: UUID
    trial: UUID
    original: License
    archived: Terms
    active: Terms
    holder: Hash
    decisions: References

    def intersect(self, current: UseScope, *, synthetic: bool = False) -> References:
        """Derive one finite review packet, even for open-ended source rights."""
        link = self.decisions
        old = current.prior.registration
        new = current.suffix.target
        if (
            References.model_validate_json(link.model_dump_json()) != link
            or self.owner != old.order.owner
            or self.owner != new.order.owner
            or self.trial != old.trial
            or self.trial != new.trial
            or self.original.key != current.prefix.rights
            or not re.fullmatch("[a-f0-9]{64}", self.holder)
            or self.holder in ("0" * 64, self.original.holder)
            or link.prefix != current.prefix.key
            or link.protocol != current.protocol
            or link.common != current.common
            or link.directory != current.directory
            or link.ticket != current.ticket
            or link.ticket == current.prefix.ticket
            or link.cutoff != current.prefix.generated
            or link.cutoff != current.cutoff
        ):
            raise PermissionError("Unrelated original or proposed scope.")
        # Validate the original at collection time without renewing it.
        history = self.archived.bind(
            self.original,
            old.targets[0],
            old.order,
            trial=self.trial,
            expected_order=old.scope,
            synthetic=synthetic,
        )
        for stamp in (link.opens, link.closes, current.deadline, current.prior.now):
            require_utc(stamp)
        stop = self.active.citation_end(
            history,
            link.opens,
            min(link.closes, current.deadline),
            synthetic=synthetic,
        )
        for row in link.uses:
            require_utc(row.right_end)
            require_utc(row.retention_end)
            stop = min(stop, row.right_end, row.retention_end)
        if not new.order.opens <= link.opens < stop <= new.order.closes:
            raise PermissionError("No common window for the reviewed uses.")
        if current.prior.now >= stop:
            raise PermissionError("Expired common use.")
        finite = link.model_copy(update={"closes": stop})
        check_uses(finite, current)
        # Bind both answers to *all* constituent rights and the two original
        # operations. Changing a permit requires a new independent review,
        # even when the earliest end stays unchanged.
        binding = digest(
            [
                "completed-use-v1",
                self.holder,
                self.active.key,
                self.original.key,
                old.seal,
                new.seal,
                link.key,
            ]
        )
        return finite.model_copy(
            update={
                "uses": tuple(
                    row.model_copy(
                        update={"permission": digest([binding, row.permission])}
                    )
                    for row in finite.uses
                )
            }
        )

    def verify(self, current: UseScope, *, synthetic: bool = False) -> References:
        """Use on every host read, including under the worker's dispatch fence."""
        require_utc(current.prior.until)
        checked = self.intersect(current, synthetic=synthetic)
        # Live checks have a separate, short custodian deadline.
        if (
            checked.key != current.approved
            or not checked.opens <= current.prior.now < checked.closes
            or current.prior.now >= current.prior.until
        ):
            raise PermissionError("No independent review of these exact rights.")
        return checked
