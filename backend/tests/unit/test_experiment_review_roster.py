"""Exercise independent duties against the native synthetic sealed roster."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    OrderedHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_review_roster import (
    VerifiedRoster,
    historical_pin,
    verify_roster,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    FirstCell,
    Progress,
    Receipt,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Checks,
    Comparison,
)
from game_market_intel.services.experiment_panel_cell import verify_cell
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    from test_experiment_panel_cell import _history
    from test_experiment_panel_relations import linked_answer
    from test_experiment_progress import POLICY
else:
    from tests.unit.test_experiment_panel_cell import _history
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_progress import POLICY


@dataclass(frozen=True, repr=False)
class _Batch:
    panel: CitedPanel
    history: tuple[Receipt, ...]
    expected: str
    allocation: str
    contexts: tuple[str, ...]
    verified: Progress
    inherited: FirstCell
    ordered: OrderedHistory
    paid: tuple[UUID, ...]
    approved: str

    def read(self) -> VerifiedRoster:
        return verify_roster(
            self.panel,
            self.history,
            expected=self.expected,
            at=self.panel.opened,
            allocation=self.allocation,
            contexts=self.contexts,
            verified=self.verified,
            inherited=self.inherited,
        )

    def comparison(self, game: int) -> Comparison:
        offset = 3 * game
        a, b, c = (u.pair for u in self.verified.results[offset : offset + 3])
        assert a and b and c
        plan = self.panel.cases[game].plan
        x, y, z = (v.first.assignment.editions for v in (a, b, c))
        return Comparison(
            plan,
            (a, b, c),
            Checks(
                freeze=plan.key,
                control_first=(x[1], y[1], z[1]),
                candidate_first=(x[0], y[0], z[0]),
                ledger_audit=digest("synthetic ledger"),
                custody_audit=digest("synthetic custody"),
                recovery_audit=digest("synthetic recovery"),
                security_audit=digest("synthetic access"),
                reading_audit=digest("synthetic reading"),
                all_clear=True,
                expected_citations=1,
                verified_citations=1,
                elapsed_ms=1,
                actual_nano=0,
                outstanding_nano=0,
            ),
        )


@pytest.fixture(scope="module")
def batch() -> _Batch:
    original = probe._original(uuid4(), uuid4())
    gap = timedelta(hours=1)
    prior = probe._projection(original, uuid4(), original.batch.closes + gap, ORDERED)
    old = prior.build()
    latest = probe._projection(original, uuid4(), old.batch.closes + gap, CHOICE)
    current = replace(latest.build(), execution=digest("new draw"), blocks=True)
    rows = probe.ordered_rows(old, uuid4(), history="b" * 64)
    history, frames = _history(old, rows)
    inherited = verify_cell(old, current, history, frames, POLICY)
    paid = (uuid4(), uuid4(), *(row.operation for row in history.entries), uuid4())
    approved = historical_pin(inherited, paid, ordered=history)
    target = replace(current, inherited=inherited)
    allocation = target.allocation()
    expected = target.key
    contexts = tuple(digest(["private", allocation, i]) for i in range(33))
    receipts: list[Receipt] = []
    for step in range(34):
        progress = target.advance(
            tuple(receipts),
            expected=expected,
            at=target.opened,
            nonce=digest(["nonce", step]),
        )
        ask = progress.next_vote
        if ask is None:
            break
        game = int(ask.sample == target.cases[1].inputs.spec.sample)
        stage, within = divmod(ask.ordinal - 1, 9)
        slot = 18 * stage + 9 * game + within - 3
        assert 0 <= slot < 33
        receipts.append(
            ask.record(
                target.cases[game].plan,
                linked_answer(ask.packet.body, disagree=slot == 1),
                context=contexts[slot],
                accounting=digest(["receipt", slot]),
                expected=ask.key,
            )
        )
    assert progress.next_vote is None and len(receipts) == 23
    return _Batch(
        target,
        tuple(receipts),
        expected,
        allocation,
        contexts,
        progress,
        inherited,
        history,
        paid,
        approved,
    )


def test_original_plan_and_independent_roles(batch: _Batch) -> None:
    verified = batch.read()
    assert len(verified.commitment) == 64
    assert batch.read().commitment == verified.commitment
    a, b = batch.comparison(0), batch.comparison(1)
    assert verified.check(a) == 0 and verified.check(b) == 1
    assert len({p.roster for p in a.pairs + b.pairs}) == 6
    assert verified.origin(0, "en") == batch.inherited.result.inherited_plan
    assert verified.origin(0, "zh-CN") == a.plan
    assert verified.origin(1, "en") == b.plan
    assert sum(u.inherited_plan is not None for u in batch.verified.results) == 1
    assert a.pairs[0].read(verified.origin(0, "en"))
    with pytest.raises(ValueError, match="Foreign vote"):
        a.pairs[0].read(a.plan)
    with pytest.raises(ValueError, match="Different review plan"):
        verified.check(replace(a, plan=verified.origin(0, "en")))
    with pytest.raises(ValueError, match="Different first-delivery votes"):
        verified.check(replace(a, pairs=b.pairs))
    first, second, third = b.pairs
    swapped = replace(first, first=first.second, second=first.first)
    with pytest.raises(ValueError, match="Different first-delivery votes"):
        verified.check(replace(b, pairs=(swapped, second, third)))
    with pytest.raises(ValueError, match="Unknown first-delivery unit"):
        verified.origin(-1, "en")


def test_independent_readback_and_preassignment(batch: _Batch) -> None:
    with pytest.raises(ValueError, match="Synthetic cited panel required"):
        replace(batch, panel=replace(batch.panel, synthetic=False)).read()
    with pytest.raises(ValueError, match="Different registered panel"):
        replace(batch, allocation=digest("other allocation")).read()
    with pytest.raises(ValueError, match="Different historical cell"):
        other_cell = replace(batch.inherited, identities=frozenset())
        replace(batch, inherited=other_cell).read()
    x, y, *remaining = batch.contexts
    with pytest.raises(ValueError, match="repeated review context"):
        replace(batch, contexts=(x, x, *remaining)).read()
    with pytest.raises(ValueError, match="Unexpected review assignment"):
        replace(batch, contexts=(y, x, *remaining)).read()
    unit = batch.verified.results[1]
    assert unit.pair
    first = unit.pair.first
    other = unit.pair.second
    wrong = first.ballot.model_copy(update={"independence": other.ballot.independence})
    drift = replace(first, ballot=wrong)
    changed = replace(unit, pair=replace(unit.pair, first=drift))
    a, _, *rest = batch.verified.results
    forged = replace(batch.verified, results=(a, changed, *rest))
    with pytest.raises(ValueError, match="Different sealed assessment"):
        replace(batch, verified=forged).read()


def test_relationship_only_ruling_and_linked_context_swap(batch: _Batch) -> None:
    result = batch.verified.results[1]
    assert result.pair and result.pair.ruling is None and result.relationship_dispute
    with pytest.raises(ValueError, match="Incomplete panel"):
        replace(batch, history=batch.history[:2]).read()
    contexts = list(batch.contexts)
    receipts = list(batch.history)
    for i, j in ((2, 3), (3, 2)):
        contexts[i] = batch.contexts[j]
        receipts[i] = receipts[i].model_copy(update={"context": contexts[i]})
        assert receipts[i].sealed == batch.history[i].sealed
    with pytest.raises(ValueError, match="Changed sealed vote"):
        replace(batch, contexts=tuple(contexts), history=tuple(receipts)).read()


def test_historical_projection_bound_beyond_reference_root(batch: _Batch) -> None:
    original = batch.read()
    unit = batch.inherited.result
    assert unit.pair and unit.relations and unit.relationship_dispute
    assert unit.pair.ruling is None
    vote = unit.pair.first
    marks = vote.ballot.left
    mark, *others = marks.items
    changed = mark.model_copy(update={"rationale": digest("different rationale")})
    left = marks.model_copy(update={"items": (changed, *others)})
    altered = replace(vote, ballot=vote.ballot.model_copy(update={"left": left}))
    assert vote.outcome() == altered.outcome()
    pair = replace(unit.pair, first=altered)
    a, b = unit.relations
    for projection in (
        replace(unit, pair=pair),
        replace(unit, relations=(replace(a, unresolved=a.unresolved + 1), b)),
    ):
        cell = replace(batch.inherited, result=projection)
        assert cell.root == batch.inherited.root
        panel = replace(batch.panel, inherited=cell)
        progress = replace(
            batch.verified, results=(projection, *batch.verified.results[1:])
        )
        copied = replace(batch, panel=panel, verified=progress)
        with pytest.raises(ValueError, match="Different historical cell"):
            copied.read()
        both = replace(copied, inherited=cell)
        assert both.read().commitment != original.commitment
        assert historical_pin(both.inherited, both.paid) != batch.approved


def test_preregister_only_the_five_original_ordered_payments(batch: _Batch) -> None:
    cell, paid, ordered = batch.inherited, batch.paid, batch.ordered
    assert historical_pin(cell, paid) == batch.approved
    outside = (uuid4(), uuid4(), *paid[2:7], uuid4())
    assert historical_pin(cell, outside, ordered=ordered) == batch.approved
    for i in range(2, 7):
        changed = (*paid[:i], uuid4(), *paid[i + 1 :])
        assert historical_pin(cell, changed) != batch.approved
        with pytest.raises(ValueError, match="Different original review history"):
            historical_pin(cell, changed, ordered=ordered)
    for invalid in (paid[:-1], (*paid[:-1], paid[0]), (UUID(int=0), *paid[1:])):
        with pytest.raises(ValueError, match="Invalid historical cell or payment"):
            historical_pin(cell, invalid)

    first, second, third, fourth, fifth = ordered.entries
    wrong = third.model_copy(update={"review_seal": digest("another seal")})
    fee = fifth.model_copy(update={"paid": fifth.paid + 1})
    for entries in (
        (first, second, wrong, fourth, fifth),
        (first, second, third, fourth, fee),
        (first, second, third, fifth, fourth),
    ):
        other = ordered.model_copy(update={"entries": entries})
        with pytest.raises(ValueError, match="Different original review history"):
            historical_pin(cell, paid, ordered=other)
    # Synchronized replacement of the history and the ledger still has to
    # respect the original operation derived from the ticket and position.
    foreign = fourth.model_copy(update={"operation": uuid4()})
    swapped = (first, second, third, foreign, fifth)
    prior = ordered.model_copy(update={"entries": swapped})
    altered = (*paid[:5], foreign.operation, *paid[6:])
    with pytest.raises(ValueError, match="Different original review history"):
        historical_pin(cell, altered, ordered=prior)
