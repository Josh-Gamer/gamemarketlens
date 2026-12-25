"""Restore a closed cited pair for review without opening the old lease.

The caller supplies a fresh protected slice, the independently confirmed
inventory approval and the terminal head. This is a pure consistency check.
It grants no right to read a slice, dispatch work, or claim a predecessor.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_delivery import advance
from game_market_intel.research_reports.quality_pair.experiment_frozen_match import (
    match_frozen,
    original_inputs,
)
from game_market_intel.research_reports.quality_pair.experiment_inventory import (
    verify_seal,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    control_answer as _answer,
)
from game_market_intel.research_reports.quality_pair.experiment_review_prefix import (
    Prefix,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint

from .experiment_native import retained_history
from .experiment_sequence import Slice

if TYPE_CHECKING:
    from .experiment_fresh_plan import HistoryRights


def restore(
    destination: Destination,
    lane: Slice,
    policy: ResearchCostPolicy,
    *,
    head: Hash,
    approval: Hash,
    at: datetime,
) -> Case:
    """Require the full unpaid suffix and each unchanged inherited reference."""
    require_utc(at)
    old, new = destination.original, destination.successor
    old.pack()
    new.pack()
    ticket = lane.ticket
    link = new.continuation
    if (
        link is None
        or old.continuation is not None
        or old.seal != link.original_seal
        or destination.binding != new.seal
        or old.trial != new.trial
        or old.order.owner != new.order.owner
        or not set(old.budget.samples).isdisjoint(new.budget.samples)
        or old.order.rules.study == new.order.rules.study
        or tuple((t.title, t.steam) for t in old.targets)
        != tuple((t.title, t.steam) for t in new.targets)
        or ticket.lane != 1
        or ticket.ticket != link.ticket
        or ticket.stopped is None
        or not ticket.stopped <= at < link.until
        or lane.head != head
    ):
        raise ValueError("Missing closed successor or wrong scope.")
    journal = Journal.read(
        new.order,
        ticket,
        lane.entries,
        lane.records,
        expected=new.scope,
        head=head,
        policy=policy,
        registration=new,
    )
    marks = journal.checkpoints
    if (
        journal.position != 23
        or len(marks) != 5
        or journal.references != link.positions
    ):
        raise ValueError("Incomplete cited first delivery.")
    rubric = Rubric.model_validate_json(marks[2].content)
    prior = rubric.prior
    verify_seal(
        marks[2],
        expected=approval,
        batch=new.scope,
        rights=new.order.selections[0].evidence_rights,
        collection=destination.collection,
        strategy=prior.strategy,
    )
    expected = reference_marks(destination, ticket.binding, prior.strategy)
    for entry, (_, _, pin) in zip(marks[:2], expected, strict=True):
        if entry.evidence != pin or entry.content != pin.encode("ascii"):
            raise ValueError("Unrelated predecessor.")
    return _delivery(new, journal, rubric, policy, at)


def restore_fresh(
    new: Registration,
    journal: Journal,
    policy: ResearchCostPolicy,
    *,
    at: datetime,
    history: "HistoryRights | None" = None,
) -> Case:
    """Rebuild from a verified native inventory after closing the second lane."""
    require_utc(at)
    t = journal.ticket
    if (
        new.continuation is None
        or t.lane != 2
        or t.stopped is None
        or not t.stopped <= at < new.continuation.until
        or len(journal.checkpoints) != 5
        or journal.references != t.references(new)
        or journal.position != 23
    ):
        raise ValueError("Missing closed fresh delivery.")
    rubric = Rubric.model_validate_json(journal.checkpoints[2].content)
    if new.frozen is not None:
        old = original_inputs(new, journal)
        if (
            history is None
            or old.strategy is None
            or len(old.strategy.bundle.histories) != 1
            or new.frozen.history_expiry > history.expires_at
        ):
            raise PermissionError("Missing current price authority.")
        price = old.strategy.bundle.histories[0].snapshot
        deadline = new.order.closes
        current = history.resolve(price.request, at, deadline)
        # Check the new grant without replacing any bytes of the control.
        retained_history(price, current, at, deadline, policy.synthetic)
        matched = match_frozen(new, journal, rubric, old)
        result = advance(journal, matched, policy, frozen=new.frozen)
        if not isinstance(result, Case):
            raise ValueError("Missing terminal comparison delivery.")
        result.restore(at)
        return result
    return _delivery(new, journal, rubric, policy, at)


def _delivery(
    new: Registration,
    journal: Journal,
    rubric: Rubric,
    policy: ResearchCostPolicy,
    at: datetime,
) -> Case:
    marks = journal.checkpoints
    inputs = Inputs.model_validate_json(marks[3].content)
    prior = rubric.prior
    offset = len(journal.references)
    ready = journal.inventory_start(new)
    prefix = None
    if journal.carried:
        link = new.continuation
        if not link or not link.review or journal.prefix != link.execution_positions:
            raise ValueError("Missing closed first review prefix.")
        prefix = Prefix.closed(
            marks[4], inputs, link.review, link.recovery, link.recheck
        )
    answers = () if prefix else tuple(_answer(s) for s in journal.steps[: 7 - offset])
    last = marks[2].recorded if prefix else journal.steps[6 - offset].completed
    if (
        rubric.excluded_inventory is None
        or inputs.spec.sample != new.targets[journal.ticket.lane - 1].sample
        or inputs.spec.study != new.order.rules.study
        or prior.deadline != new.order.closes
        or last is None
        or not ready <= prior.at <= marks[2].recorded <= last <= marks[3].recorded
        or (rubric.inherited is not None) != (offset == 3)
        or offset == 3
        and (
            digest(inputs.spec.upstream) != rubric.inherited
            or journal.ticket.lane == 1
            and (
                not new.continuation
                or not new.continuation.draft
                or not new.continuation.draft.binds(prior.strategy)
            )
            or journal.ticket.lane == 2
            and (
                new.third is None
                or not new.third.checked <= ready
                or marks[1].evidence != new.third.strategy_proof
            )
        )
        or inputs.spec.upstream[offset:]
        != tuple(
            digest([i, a.request_hash, a.response_id, fingerprint(a.value)])
            for i, a in enumerate(answers[:-4], offset + 1)
        )
    ):
        raise ValueError("Changed first delivery, draft or rubric.")
    matched = rubric.pair(
        new.order.owner,
        rubric.excluded_inventory,
        answers[-4:],
        inputs,
        new.order.rules,
        last,
        verified_controls=prefix.pins.controls if prefix else None,
    )
    result = advance(journal, matched, policy, prefix=prefix)
    if not isinstance(result, Case):
        raise ValueError("Missing terminal delivery.")
    result.restore(at)
    return result
