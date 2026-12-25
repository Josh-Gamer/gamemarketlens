"""SC160. A settled third answer has a different ticket, clock and ledger."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
import test_experiment_registered_admission as prior
from pydantic import BaseModel
from test_experiment_progress import POLICY, Storage

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.core import wire
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
    SettledComparison,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import output_caps
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.services.experiment_continuation import Use
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    CONTRACT as OPERATOR,
)
from game_market_intel.storage.postgresql.registered_recovery_catalog import (
    CONTRACT as REGISTERED,
)
from game_market_intel.storage.postgresql.seal_recovery_catalog import CONTRACT as SEAL
from tools.experiment_comparison_review import ThirdInspection, third_authority
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds


def test_only_draft_can_use_settled_lease() -> None:
    from game_market_intel.storage.postgresql.third_recovery_catalog import CONTRACT

    assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=CONTRACT) == 60
    for count in (0, 1, 2, 4):
        with pytest.raises(PermissionError):
            fence_lease_seconds(probe=None, lane=2, count=count, catalog=CONTRACT)


pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = prior.probe


class Synthetic(BaseModel):
    count: int


def _next(old: Registration, third: SettledComparison) -> Registration:
    link = old.continuation
    assert link and link.lookup_retry and link.lookup_retry.observer
    assert old.comparison and old.citation
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in old.targets)
    order = old.order.model_copy(
        update={
            "opens": old.order.opens + timedelta(days=1),
            "closes": old.order.closes + timedelta(days=1),
            "approval": digest("independent new approval"),
            "rules": old.order.rules.model_copy(update={"study": uuid4()}),
            "selections": tuple(
                p.model_copy(update={"sample": t.sample, "target": t.key})
                for p, t in zip(old.order.selections, targets, strict=True)
            ),
        }
    )
    budget = old.budget.after_research(third.consumed).model_copy(
        update={
            "scope": order.key,
            "study": order.rules.study,
            "approval": order.approval,
            "samples": tuple(t.sample for t in targets),
        }
    )
    citation = old.citation.model_copy(update={"until": order.closes})
    retry = link.lookup_retry.model_copy(
        update={
            "observer": link.lookup_retry.observer.model_copy(
                update={"citation": citation}
            ),
            "comparison": old.comparison.model_copy(
                update={"until": order.closes, "authority": digest("new paid uses")}
            ),
            "third": third,
        }
    )
    return old.model_copy(
        update={
            "targets": targets,
            "order": order,
            "budget": budget,
            "scope": order.key,
            "continuation": link.model_copy(
                update={"until": order.closes, "lookup_retry": retry, "ticket": uuid4()}
            ),
        }
    )


type Review = tuple[Registration, ThirdInspection, prog.Proposal]


@pytest.fixture(scope="module")
def review(probe: SourceProbe) -> Review:
    for contract in (REGISTERED, OPERATOR, SEAL):
        probe = prior._successor(probe, contract)
    old, ticket = probe.packet, probe.ticket
    assert old.citation and old.comparison and ticket.ticket != old.comparison.ticket
    store = Storage(old.order, 2, ticket.binding, registration=old)
    store.ticket = ticket
    root, proof = old.citation.proof, digest("signed strategy")
    store.append("collection", 0, root.encode("ascii"), root)
    store.append("strategy", 2, proof.encode("ascii"), proof)
    pending = Awaiting(3, wire("synthetic", "{}", Synthetic, output_caps()[2]))
    proposal = prog.packet(store.recover(), old.targets[1].sample, pending)
    action = prog.Action("prepare", store.tip, proposal)
    store.record(action, "resp_synthetic", {"count": 1})
    row = store.rows[0]
    assert row.response and row.consumed
    ledger = digest(row.model_dump(mode="json"))
    opens = old.order.opens + timedelta(days=1)
    until = old.order.closes + timedelta(days=1)
    use = Use(
        kind="settled",
        position=3,
        original=ledger,
        permission=digest("independent third permission"),
        purposes="both-arms-blind-adjudication-restricted-display-export-retention-v1",
        valid_from=opens,
        right_end=until,
        retention_end=until,
        withdrawn=False,
    )
    third = SettledComparison(
        version="settled-comparison-v1",
        prior_seal=old.seal,
        ticket=ticket.ticket,
        sample=row.sample,
        operation=row.operation,
        head=store.tip,
        root=root,
        root_head=store.entries[0].head,
        strategy_proof=proof,
        scope=digest("prior scope"),
        review=digest("prior review"),
        receipt=digest("prior receipt"),
        inventory=digest("prior inventory"),
        checked=store.entries[0].recorded,
        approved=store.entries[1].recorded,
        completed=store.now,
        request=store.entries[2].checksum,
        response=store.entries[4].checksum,
        response_hash=row.response,
        consumed=row.consumed,
        ledger=ledger,
        authority=third_authority(
            prior_seal=old.seal,
            head=store.tip,
            ledger=ledger,
            opens=opens,
            until=until,
            use=use,
        ),
    )
    current = _next(old, third)
    current.pack()
    stopped = ticket.model_copy(update={"stopped": store.now + timedelta(seconds=1)})
    attempt = ThirdInspection(old, stopped, tuple(store.entries), row, use, POLICY)
    return current, attempt, proposal


def test_original_third_replayed_once_without_new_operation(review: Review) -> None:
    current, attempt, proposal = review
    third, pair = current.third, current.comparison
    assert third and pair and attempt.replay(current).value == {"count": 1}
    assert current.comparison_debit == pair.consumed + third.consumed
    fresh = Storage(current.order, 2, digest("current task"), registration=current)
    deadline = min(current.order.closes, fresh.ticket.opens + timedelta(minutes=9))
    fresh.ticket = fresh.ticket.model_copy(update={"deadline": deadline})
    fresh.append("collection", 0, third.root.encode("ascii"), third.root)
    proof = third.strategy_proof
    fresh.append("strategy", 2, proof.encode("ascii"), proof)
    journal = fresh.recover()
    assert journal.references == (*pair.operations, third.operation)
    assert journal.steps == () and journal.position == 3
    assert journal.draft_completion(current) == third.completed
    assert journal.inventory_start(current) == fresh.now
    with pytest.raises(ValueError, match="never a new proposal"):
        prog.compare(journal, proposal, POLICY)


def test_rebound_or_unsettled_third_cannot_be_endorsed(review: Review) -> None:
    current, attempt, _ = review
    ticket, row = attempt.ticket, attempt.record
    for changed in (
        replace(attempt, ticket=ticket.model_copy(update={"ticket": uuid4()})),
        replace(attempt, ticket=ticket.model_copy(update={"stopped": None})),
        replace(attempt, ticket=ticket.model_copy(update={"stopped": ticket.opens})),
        replace(attempt, record=row.model_copy(update={"postings": ()})),
        replace(attempt, record=row.model_copy(update={"response": digest("other")})),
        replace(attempt, entries=attempt.entries[:-1]),
    ):
        with pytest.raises((PermissionError, ValueError)):
            changed.replay(current)


def test_third_requires_permission_for_the_full_interval(review: Review) -> None:
    current, attempt, _ = review
    early = current.order.closes - timedelta(microseconds=1)
    for change in (
        {"withdrawn": True},
        {"position": 2},
        {"original": digest("other posting")},
        {"permission": digest("different authority")},
        {"valid_from": current.order.opens + timedelta(microseconds=1)},
        {"retention_end": early},
        {"right_end": early},
    ):
        with pytest.raises(PermissionError):
            replace(attempt, use=attempt.use.model_copy(update=change)).replay(current)
