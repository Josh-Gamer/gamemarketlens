"""Reconstruct the two already paid control requests without issuing another."""

from collections.abc import Generator
from dataclasses import asdict, replace
from datetime import timedelta
from uuid import uuid4

import pytest
from experiment_observer_worker import make_archive, make_scenario
from test_experiment_lookup_retry import _retry
from test_experiment_native import drive
from test_experiment_observer_driver import _BASE
from test_experiment_progress import POLICY, Storage

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.services.experiment_projection_citation import documents
from game_market_intel.services.experiment_source_review import Proposal, Witness
from tools.experiment_comparison_answers import inspect_prefix
from tools.experiment_observer_inventory import _Original


def test_closed_second_scope_and_replay() -> None:
    case = make_scenario(_BASE)
    old = make_archive(
        case,
        at=_BASE - timedelta(minutes=5),
        retry=_retry(case.permits[:14]),
        sample=uuid4(),
        ticket=uuid4(),
        study=uuid4(),
        approval=digest("earlier window"),
        prior_head=digest("earlier first lane"),
    )
    link = case.packet.continuation
    assert link and link.sealed
    trace = old.original.trace
    current = case.with_history(
        trial=case.packet.trial,
        sealed=link.sealed,
        permits=old.permits,
        retry=old.retry,
        original_trace=trace,
    )
    p, t = current.packet, current.ticket
    item = p.citation
    assert item
    pin = Proposal.cited(item, t.binding, t.opens)
    w = Witness(
        **pin.model_dump(),
        inventory=item.inventory,
        proposed=t.opens,
        approved=t.opens,
    )
    ctx = _Original(
        p,
        t,
        w,
        trace,
        current.plan,
        current.sources,
        (current.authority.expected.head,),
        (current.report,),
        frozenset(k for snap in current.sources.live for k in snap.permits),
    )
    raw = tuple((r.slot, r.content) for r in old.rows)
    data = ctx.rebuild(list(documents(p, raw)))
    assert data.key != item.scope

    def root() -> Generator[Awaiting, Answer, JointReportExport]:
        return data.root(expected=data.key, deadline=t.deadline, synthetic=True)

    store = Storage(p.order, 2, t.binding, registration=p)
    store.ticket, store.now = t, t.opens
    store.append("collection", 0, pin.proof.encode("ascii"), pin.proof)
    _, replies = drive(root(), range(1, 3))
    for reply in replies:
        act = prog.replay(store.recover(), data.sample, root(), POLICY, 1, 2, [])
        assert isinstance(act, prog.Action)
        store.record(act, reply.response_id, reply.value)
    closed = t.model_copy(update={"stopped": store.now + timedelta(seconds=250)})
    frozen = replace(ctx, ticket=closed)
    original = tuple(store.entries)
    records = tuple(store.rows)
    paid, quote = inspect_prefix(
        frozen, raw, original, records, head=store.tip, policy=POLICY
    )
    assert paid.consumed == store.spent and paid.consumed > 0
    assert paid.collection == data.key and paid.head == original[-1].head
    assert quote.steam_app_id == p.targets[1].steam
    assert all(a.response_id not in str(asdict(paid)) for a in replies)
    assert len(set(paid.inputs + paid.outputs)) == 4
    for lane, rows, log, ledger, head in (
        (ctx, raw, original, records, store.tip),
        (
            replace(frozen, proposal=w.model_copy(update={"approved": None})),
            raw,
            original,
            records,
            store.tip,
        ),
        (frozen, raw[::-1], original, records, store.tip),
        (frozen, raw, original[:-1], records, store.tip),
        (frozen, raw, original, records[::-1], store.tip),
        (frozen, raw, original, records, original[-2].head),
    ):
        with pytest.raises((ValueError, PermissionError)):
            inspect_prefix(lane, rows, log, ledger, head=head, policy=POLICY)
    assert tuple(store.entries) == original and tuple(store.rows) == records
