"""Restore a closed cited pair for review without opening the old lease.

The caller supplies a fresh protected slice, the independently confirmed
inventory approval and the terminal head. This is a pure consistency check.
It grants no right to read a slice, dispatch work, or claim a predecessor.
"""

from datetime import datetime
from uuid import uuid5

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_delivery import advance
from game_market_intel.research_reports.quality_pair.experiment_inventory import (
    verify_seal,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Step,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
    reference_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import answered
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint

from .experiment_sequence import Slice


def _answer(step: Step) -> Answer:
    row = step.ledger
    reply = answered(step)
    if step.request is None or reply.value is None or step.completed is None:
        raise ValueError("No settled observation.")
    binding = step.request.binding(row.operation, row.slot)
    request = binding.request_sha256
    parent = step.prepared.ticket
    if row.operation != uuid5(parent, f"control-v1/{row.slot}") or row.pin != digest(
        [
            "control-v1",
            str(parent),
            str(row.sample),
            row.slot,
            request,
            charges()[row.slot - 1],
        ]
    ):
        raise ValueError("Different shared or control observation.")
    return Answer(request, reply.remote.response_id, reply.value)


def restore(
    destination: Destination,
    lane: Slice,
    policy: ResearchCostPolicy,
    *,
    head: Hash,
    approval: Hash,
    at: datetime,
) -> Case:
    """Require the complete sealed 3–23 transcript and the unchanged two references."""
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
        or journal.references != link.operations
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
        or journal.references
        or journal.position != 23
    ):
        raise ValueError("Missing closed fresh delivery.")
    rubric = Rubric.model_validate_json(journal.checkpoints[2].content)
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
    answers = tuple(_answer(step) for step in journal.steps[: 7 - offset])
    draft_at = journal.steps[2 - offset].completed
    last = journal.steps[6 - offset].completed
    if (
        rubric.excluded_inventory is None
        or inputs.spec.sample != new.targets[journal.ticket.lane - 1].sample
        or inputs.spec.study != new.order.rules.study
        or prior.deadline != new.order.closes
        or draft_at is None
        or last is None
        or not draft_at <= prior.at <= marks[2].recorded <= last <= marks[3].recorded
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
    )
    result = advance(journal, matched, policy)
    if not isinstance(result, Case):
        raise ValueError("Missing terminal delivery.")
    result.restore(at)
    return result
