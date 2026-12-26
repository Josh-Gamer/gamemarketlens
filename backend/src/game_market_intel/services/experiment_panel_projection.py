"""Reconstruct two sealed R1 cases for an independently approved R2 panel.

Only the authenticated reader can establish closure, signature authenticity,
current permissions and independence. It supplies separate ordered readbacks
and the approved projection pin. No grant, vote or fee record is copied.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    evidence_key,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    CitedPanel,
)
from game_market_intel.research_reports.strategy_contract import Hash

from . import experiment_review
from .experiment_sealed_projection import _outputs, project


class Lane(Frozen):
    """One certified research closure, inventory signature and new use."""

    head: Hash
    case: Hash
    signature: Hash
    closed: datetime
    authority: Hash
    retain_until: datetime
    revoked: bool
    evidence: tuple[EvidenceUse, ...] = Field(min_length=1, max_length=192, repr=False)


def projection_pin(
    previous: CitedPanel,
    registration: Registration,
    lanes: tuple[Lane, Lane],
    *,
    withdrawn: datetime,
) -> Hash:
    """Pin both uses, the withdrawn panel and new registration before opening."""
    require_utc(withdrawn)
    return digest(
        [
            "sealed-panel-projection-r2",
            previous.key,
            withdrawn.isoformat(),
            registration.seal,
            [evidence_key(lane) for lane in lanes],
        ]
    )


def _rights(
    previous: CitedPanel,
    registration: Registration,
    lanes: tuple[Lane, Lane],
) -> None:
    """Check both complete use inventories before replaying either case."""
    old = previous.registration
    end = registration.order.closes
    seen = {
        item.license_sha256 for case in previous.cases for item in case.custody.evidence
    }
    for i, (case, lane) in enumerate(zip(previous.cases, lanes, strict=True)):
        if case.inputs.strategy is not None:
            case.inputs.strategy.bundle.require_retained(end)
        require_utc(lane.closed)
        require_utc(lane.retain_until)
        require_utc(case.plan.at)
        require_utc(case.plan.deadline)
        if (
            lane.case != case.key
            or not case.plan.at <= lane.closed < case.plan.deadline
            or lane.revoked
            or lane.retain_until <= end
            or lane.authority != registration.order.selections[i].evidence_rights
            or lane.authority == old.order.selections[i].evidence_rights
            or len(case.custody.evidence) != len(lane.evidence)
        ):
            raise ValueError("Different closure or missing joint use.")
        for prior, use in zip(case.custody.evidence, lane.evidence, strict=True):
            use.check(end)
            if (
                (use.key, use.record) != (prior.key, prior.record)
                or use.license_sha256 == "0" * 64
                or use.license_sha256 in seen
            ):
                raise ValueError("Changed evidence or repeated use receipt.")
            seen.add(use.license_sha256)


def _copy(
    case: Case,
    current: Registration,
    lane: Lane,
    index: int,
) -> Case:
    rules = current.order.rules
    # Keep project and its _rebind replay on the original review contract.
    # Only the resulting copy may then use the new blind review instructions.
    bound = project(
        case,
        expected=lane.case,
        closed=lane.closed,
        at=current.order.opens,
        deadline=current.order.closes,
        sample=current.targets[index].sample,
        rules=rules.model_copy(
            update={"review_protocol": case.plan.rules.review_protocol}
        ),
        uses=lane.evidence,
    )
    original = case.inputs
    if (
        bound.inputs.spec.model_copy(
            update={"study": original.spec.study, "sample": original.spec.sample}
        )
        != original.spec
        or bound.inputs.model_copy(
            update={"spec": original.spec, "lineage": original.lineage}
        )
        != original
        or bound.custody.model_copy(update={"evidence": case.custody.evidence})
        != case.custody
        or bound.criteria != case.criteria
        or bound.plan.inventory != case.plan.inventory
        or bound.plan.declaration.subject_sha256 != case.plan.declaration.subject_sha256
    ):
        raise ValueError("Changed research input, evidence or scoring unit.")
    return replace(bound, plan=bound.plan.model_copy(update={"rules": rules}))


def _same_history(
    old: Registration, current: Registration, allocation: Hash | None = None
) -> bool:
    """Compare every historical field, including failures and per-call costs.

    Only the new ticket, verified allocation and three use cutoffs can move.
    This never promotes an old receipt to a current grant. Both independent
    inventories are required in addition to the historical comparison.
    """
    before, after = old.continuation, current.continuation
    if before is None or after is None or old.frozen != current.frozen:
        return False
    end = current.order.closes
    history = before.lookup_retry
    if history is not None:
        observer = history.observer
        paid = history.comparison
        if observer is not None and observer.citation is not None:
            citation = observer.citation.model_copy(update={"until": end})
            observer = observer.model_copy(update={"citation": citation})
        if paid is not None:
            paid = paid.model_copy(update={"until": end})
        history = history.model_copy(update={"observer": observer, "comparison": paid})
    expected = before.model_copy(
        update={
            "ticket": after.ticket,
            "until": end,
            "lookup_retry": history,
            "allocation": before.allocation if allocation is None else allocation,
        }
    )
    return after == expected and after.ticket != before.ticket


def project_panel(
    previous: CitedPanel,
    registration: Registration,
    lanes: tuple[Lane, Lane],
    *,
    expected: Hash,
    heads: tuple[Hash, Hash],
    signatures: tuple[Hash, Hash],
    withdrawn: datetime,
    opened: datetime,
    at: datetime,
    allocation: Hash | None = None,
) -> CitedPanel:
    """Check the fixed R1 to R2 transition. Preserve both historical heads."""
    old = previous.registration
    old.pack()
    registration.pack()
    source, target = old.order, registration.order
    first, second = (Lane.model_validate(lane.model_dump()) for lane in lanes)
    lanes = first, second
    for stamp in (previous.opened, first.closed, second.closed, withdrawn, opened, at):
        require_utc(stamp)
    linked = target.rules.review_protocol
    original = experiment_review.protocol()
    pins = {
        *heads,
        *signatures,
        first.case,
        second.case,
        first.authority,
        second.authority,
    }
    if (
        projection_pin(previous, registration, lanes, withdrawn=withdrawn) != expected
        or previous.batch != source
        or len(previous.cases) != 2
        or len(old.targets) != 2
        or old.continuation is None
        or registration.continuation is None
        or not _same_history(old, registration, allocation)
        or (not previous.synthetic and allocation is None)
        or (not previous.synthetic and old.frozen is None)
        or registration.trial != old.trial
        or target.owner != source.owner
        or target.approval in (source.approval, "0" * 64)
        or source.rules.review_protocol != original
        or linked == original
        or linked not in PANEL_PROTOCOLS
        or not experiment_review.matches_protocol(linked)
        or target.rules
        != source.rules.model_copy(
            update={"study": target.rules.study, "review_protocol": linked}
        )
        or {
            registration.continuation.ticket,
            target.rules.study,
            *registration.budget.samples,
        }
        & {
            old.continuation.ticket,
            source.rules.study,
            *old.budget.samples,
            *old.continuation.execution_positions,
            *old.second_execution,
        }
        or tuple((t.title, t.steam) for t in registration.targets)
        != tuple((t.title, t.steam) for t in old.targets)
        or heads != previous.heads
        or heads != (first.head, second.head)
        or signatures != (first.signature, second.signature)
        or len(pins) != 8
        or "0" * 64 in pins
        or not first.closed <= second.closed <= previous.opened <= withdrawn
        or not withdrawn <= target.opens <= opened <= at < target.closes
        or at - opened >= timedelta(seconds=target.rules.max_seconds)
    ):
        raise ValueError("Unconfirmed R2 scope or historical review.")
    _rights(previous, registration, lanes)
    before = previous._check(previous.key, previous.opened)
    copies = tuple(
        _copy(case, registration, lanes[i], i) for i, case in enumerate(previous.cases)
    )
    panel = CitedPanel(
        target,
        copies,
        previous.reviewers,
        opened,
        registration,
        tuple(item.binding for item in markers(registration)),
        previous.synthetic,
    )
    after = panel._check(panel.key, at)
    for a, b in zip(before, after, strict=True):
        if (
            a.canonical != b.canonical
            or a.baseline != b.baseline
            or a.result.delivery != b.result.delivery
            or a.result.editions != b.result.editions
            or a.result.audit != b.result.audit
            or _outputs(a.result) != _outputs(b.result)
        ):
            raise ValueError("Changed sealed result or review history.")
    return panel
