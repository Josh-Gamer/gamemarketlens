"""Preflight the paid comparison metadata without reading study bodies."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING

from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)

if TYPE_CHECKING:
    from .experiment_deployment import Manifest
    from .experiment_repair import ThirdRepair


def identity(packet: Registration, current: Manifest) -> str:
    """Bind reconstruction inputs to the three distinct original operations."""
    pin, pair = packet.third, packet.comparison
    following = current.cited.following if current.cited else None
    if (
        pin is None
        or pair is None
        or following is None
        or current.enrollment is None
        or len(current.enrollment.plans) != 2
        or len(following.grants) != 1
        or len(following.scopes) != 1
        or following.paid_target_run is None
        or following.paid_history_expiry is None
        or following.original_trace is None
        or following.comparison_trace is None
        or pin.ticket == pair.ticket
    ):
        raise PermissionError("Incomplete paid request metadata.")
    plan = current.enrollment.plans[1]
    run = following.paid_target_run
    (grant,) = following.grants
    ids = (run, grant.run, grant.manifest, plan.run, following.ticket)
    if len(set(ids)) != len(ids) or not all(value.int for value in ids):
        raise PermissionError("Conflicting paid report identities.")
    return digest(
        [
            "settled-request-identity-v1",
            packet.seal,
            plan.key,
            pair.model_dump(mode="json"),
            pin.model_dump(mode="json"),
            "report-" + digest(str(run))[:12],
            following.model_dump(mode="json"),
        ]
    )


def verify(packet: Registration, current: Manifest, repair: ThirdRepair) -> None:
    """Require an independent pin and reconstruct the entire issuing manifest."""
    repair.match(packet, repair.execution)
    cited = current.cited
    following = cited.following if cited else None
    if (
        cited is None
        or following is None
        or following.ticket != repair.ticket
        or repair.identity != identity(packet, current)
        or sha256(current.model_dump_json().encode()).hexdigest() != repair.manifest
    ):
        raise PermissionError("Unverified paid request metadata.")
    (grant,) = following.grants
    prior = replace(grant, run=repair.replaced_run, manifest=repair.replaced_manifest)
    original = following.model_copy(
        update={"grants": (prior,), "paid_target_run": None}
    )
    restored = current.model_copy(
        update={"cited": cited.model_copy(update={"following": original})}
    )
    if (
        grant.run == prior.run
        or grant.manifest == prior.manifest
        or sha256(restored.model_dump_json().encode()).hexdigest()
        != repair.original_manifest
    ):
        raise PermissionError("Unrelated changes to issuing manifest.")


def preflight(
    packet: Registration, current: Manifest, old: Registration, saved: Manifest
) -> str:
    """Check pinned configuration before admission and again before any read."""
    pin = packet.third
    pair, previous = packet.comparison, old.comparison
    earlier = saved.cited.following if saved.cited else None
    later = current.cited.following if current.cited else None
    if (
        pin is None
        or pair is None
        or previous is None
        or earlier is None
        or later is None
        or old.third is not None
        or earlier.paid_target_run is not None
        or saved.enrollment is None
        or current.enrollment is None
        or old.seal != saved.mandate.seal
        or packet.seal != current.mandate.seal
        or old.seal != pin.prior_seal
        or old.order.owner != packet.order.owner
        or old.trial != packet.trial
        or old.citation is None
        or packet.citation is None
        or old.citation.model_dump(exclude={"check", "until"})
        != packet.citation.model_dump(exclude={"check", "until"})
        or old.seal_retry != packet.seal_retry
        or old.dispatch_retry != packet.dispatch_retry
        or old.order.rules.study == packet.order.rules.study
        or old.order.approval == packet.order.approval
        or (earlier.ticket, earlier.sample) != (pin.ticket, pin.sample)
        or later.sample != packet.targets[1].sample
        or earlier.ticket == later.ticket
        or previous.model_dump(exclude={"authority", "until"})
        != pair.model_dump(exclude={"authority", "until"})
    ):
        raise PermissionError("Unrelated paid request chain.")
    before = saved.enrollment.review(old)
    after = current.enrollment.review(packet)
    if later.paid_target_run != before.live[1].plan.run:
        raise PermissionError("Historical target report mismatch.")
    if earlier.grants != later.grants:
        raise PermissionError("Historical competitor identity mismatch.")
    if (
        before.order.lanes[1].retained != after.order.lanes[1].retained
        or before.live[1].plan.target.steam != after.live[1].plan.target.steam
        or earlier.root != later.root
        or earlier.mapping != later.mapping
        or earlier.screening.model_dump(exclude={"permission", "captured", "facts"})
        != later.screening.model_dump(exclude={"permission", "captured", "facts"})
        or len(earlier.screening.facts) != len(later.screening.facts)
        or any(
            a.model_dump(exclude={"expires"}) != b.model_dump(exclude={"expires"})
            for a, b in zip(earlier.screening.facts, later.screening.facts, strict=True)
        )
        or earlier.scopes != later.scopes
        or earlier.original_trace != later.original_trace
        or earlier.comparison_trace != later.comparison_trace
        or earlier.history.expires_at != later.paid_history_expiry
        or earlier.history.model_dump(exclude={"expires_at"})
        != later.history.model_dump(exclude={"expires_at"})
        or len(earlier.terms) != len(later.terms)
        or any(
            a.model_dump(exclude={"expires_at"}) != b.model_dump(exclude={"expires_at"})
            for a, b in zip(earlier.terms, later.terms, strict=True)
        )
    ):
        raise PermissionError("Different paid source or rights metadata.")
    return identity(packet, current)
