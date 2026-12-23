"""Replay two paid answers against the exact second-game collection.

Pure, in-memory checks only. The caller must independently establish read
authority, source custody, ticket closure and the ledger in one snapshot.
Do not serialize the historical journal, data or replies.
"""

from dataclasses import dataclass, replace
from datetime import datetime

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    control_answer,
)
from game_market_intel.services.experiment_native_replay import FreshLane
from game_market_intel.services.experiment_projection_citation import (
    documents,
    original,
    require_group,
)
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from tools.experiment_observer_inventory import _Original


@dataclass(frozen=True)
class Paid:
    """Non-text commitments, in physical position order."""

    head: str
    ledger: str
    collection: str
    inputs: tuple[str, str]
    outputs: tuple[str, str]
    completed: datetime
    consumed: int


def verify_answers(
    lane: FreshLane,
    journal: Journal,
    policy: ResearchCostPolicy,
) -> Paid:
    t, p = journal.ticket, lane.registration
    rows = journal.steps
    if (
        t.lane != 2
        or t.stopped is None
        or len(journal.checkpoints) != 1
        or journal.references
        or len(rows) != 2
        or rows[1].completed is None
        or not rows[1].completed <= t.stopped < t.deadline
        or any(s.state != "done" for s in rows)
    ):
        raise PermissionError("Missing closed control observations.")
    mark = journal.checkpoints[0]
    root = lane.root(t, mark.recorded, synthetic=policy.synthetic)
    if (
        root.proof != mark.evidence
        or root.payload != mark.content
        or root.head != mark.prior
        or (mark.kind, mark.position) != ("collection", 0)
    ):
        raise PermissionError("Changed collection checkpoint.")
    paid = tuple(control_answer(step) for step in rows)
    actual: list[Answer] = []
    report = lane.original(journal, policy, actual)
    if (
        isinstance(report, Action)
        or tuple(actual) != paid
        or len(paid) != 2
        or any(s.ledger.consumed is None for s in rows)
    ):
        raise PermissionError("Incomplete paid replay.")
    return Paid(
        journal.head,
        digest([p.seal, journal.head, [s.ledger.binding() for s in rows]]),
        lane.data.key,
        (rows[0].prepared.checksum, rows[1].prepared.checksum),
        (digest(paid[0].value), digest(paid[1].value)),
        rows[1].completed,
        sum(s.ledger.consumed or 0 for s in rows),
    )


def inspect_prefix(
    context: _Original,
    retained: tuple[tuple[int, bytes], ...],
    entries: tuple[Entry, ...],
    records: tuple[Record, ...],
    *,
    head: str,
    policy: ResearchCostPolicy,
) -> tuple[Paid, NativePriceBinding]:
    """Use the cited documents at their original time and the SC152 use receipt."""
    ctx = context
    p, t, plan, witness = ctx.packet, ctx.ticket, ctx.plan, ctx.proposal
    first, fresh = ctx.sources.live
    pin = original(p, t, ctx.trace, fresh.permits)
    if (
        t.stopped is None
        or p.citation != pin
        or plan.ticket != t.ticket
        or plan.sample != p.targets[1].sample
        or plan.original_trace != ctx.trace
        or plan.history.synthetic != policy.synthetic
        or plan.mapping is not None
        or ctx.seen != first.permits | fresh.permits
        or fresh.generated is not None
        or witness.approved is None
        or len(entries) != 7
        or len(records) != 2
        or not t.opens
        <= witness.checked
        <= witness.proposed
        <= witness.approved
        <= entries[0].recorded
        < t.stopped
    ):
        raise PermissionError("Missing closed lane or signed citation.")
    journal = Journal.read(
        p.order,
        t,
        entries,
        records,
        expected=p.scope,
        head=head,
        policy=policy,
        registration=p,
    )
    docs = documents(p, retained)
    for doc in docs:
        require_group(doc, ctx.trace, pin.cutoff)
    quote = docs[-1].data
    if not isinstance(quote, ItadSnapshot) or not isinstance(
        quote.binding, NativePriceBinding
    ):
        raise PermissionError("Missing native quote.")
    data = ctx.rebuild(list(docs))
    sources = replace(
        ctx.sources, live=(first, replace(fresh, generated=data.generated))
    )
    lane = FreshLane(
        p, ctx.previous, ctx.earlier, sources, data, ctx.trace, rebound=data.key
    )
    if (
        data.key == pin.scope
        or witness.inventory != pin.inventory
        or plan.proposal(lane, t, witness.checked).values() != witness.values()
    ):
        raise PermissionError("Different rebound citation.")
    return verify_answers(lane, journal, policy), quote.binding
