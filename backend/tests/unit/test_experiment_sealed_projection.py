"""Synthetic sealed-pair projection with the original failed and paid history."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import pytest
from test_experiment_progress import POLICY
from test_experiment_review_resume import RecheckFixture, recheck_fixture

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Destination,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    Rules,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case
from game_market_intel.services.experiment_closed_pair import restore
from game_market_intel.services.experiment_sealed_projection import project
from game_market_intel.services.experiment_sequence import Slice


@dataclass(frozen=True, repr=False)
class Projection:
    previous: Case
    expected: str
    closed: datetime
    at: datetime
    deadline: datetime
    sample: UUID
    rules: Rules
    uses: tuple[EvidenceUse, ...]

    def build(self) -> Case:
        return project(
            self.previous,
            expected=self.expected,
            closed=self.closed,
            at=self.at,
            deadline=self.deadline,
            sample=self.sample,
            rules=self.rules,
            uses=self.uses,
        )


@pytest.fixture(scope="module")
def history() -> RecheckFixture:
    return recheck_fixture()


@pytest.fixture(scope="module")
def request_case(history: RecheckFixture) -> Projection:
    reg, lane = history.current, history.new
    closed = lane.ticket.stopped
    assert closed and lane.recover().position == 23
    previous = restore(
        Destination(history.origin, reg, history.after.collection, reg.seal),
        Slice(lane.ticket, tuple(lane.entries), tuple(lane.rows), lane.tip, ()),
        POLICY,
        head=lane.tip,
        approval=history.after.key,
        at=closed,
    )
    at = previous.plan.deadline + timedelta(hours=12)
    deadline = at + timedelta(hours=9)
    rights = tuple(
        item.model_copy(
            update={
                "valid_until": deadline + timedelta(seconds=1),
                "license_sha256": digest(["new-purpose", item.key, item.record]),
            }
        )
        for item in previous.custody.evidence
    )
    rules = previous.plan.rules.model_copy(update={"study": uuid4()})
    return Projection(
        previous, previous.key, closed, at, deadline, uuid4(), rules, rights
    )


def test_project_closed_case(history: RecheckFixture, request_case: Projection) -> None:
    p = request_case
    lane = history.new
    original = p.previous
    before = lane.spent, tuple(lane.entries), tuple(lane.rows), original.material
    with pytest.raises(ValueError):
        original.restore(p.at)
    old = original.restore(p.closed)
    fresh = p.build()
    assert fresh == p.build()
    assert fresh.key != p.expected
    assert fresh.inputs.spec.sample == p.sample
    assert fresh.inputs.spec.study == p.rules.study
    assert fresh.inputs.graph() == original.inputs.graph()
    assert fresh.criteria == original.criteria
    assert fresh.plan.inventory == original.plan.inventory
    assert fresh.custody.evidence == p.uses
    assert fresh.inputs.lineage != original.inputs.lineage
    saved = fresh.restore(p.at)
    assert saved.canonical == old.canonical and saved.baseline == old.baseline
    assert saved.result.delivery == old.result.delivery
    assert saved.result.editions == old.result.editions
    assert saved.result.audit == old.result.audit
    link = history.current.continuation
    assert link and link.recovery and saved.result.audit
    normalized = saved.result.audit.finals[0].review.model_dump_json().encode()
    assert sha256(normalized).hexdigest() == link.recovery.product
    for a, b in zip(old.result.steps, saved.result.steps, strict=True):
        if a is None:
            assert b is None
        else:
            assert b and a.input_sha256 != b.input_sha256
            assert (a.output_sha256, a.decision) == (b.output_sha256, b.decision)
    after = lane.spent, tuple(lane.entries), tuple(lane.rows), original.material
    assert before == after
    with pytest.raises(ValueError):
        fresh.restore(p.deadline)


def test_new_window_can_follow_verified_early_closure(request_case: Projection) -> None:
    p = request_case
    early = replace(p, at=p.closed, deadline=p.closed + timedelta(hours=1))
    assert early.at < p.previous.plan.deadline
    assert early.build().restore(early.at).result.audit
    with pytest.raises(ValueError):
        replace(early, uses=p.previous.custody.evidence).build()


def test_wrong_binding_or_time_is_rejected(request_case: Projection) -> None:
    p = request_case
    old = p.previous
    tick = timedelta(microseconds=1)
    for bad in (
        replace(p, expected=digest("unrelated")),
        replace(p, closed=old.plan.at - tick),
        replace(p, closed=old.plan.deadline),
        replace(p, at=p.closed - tick, deadline=p.closed + tick),
        replace(p, at=p.deadline),
        replace(p, deadline=p.deadline + tick),
        replace(p, closed=p.closed.replace(tzinfo=None)),
        replace(p, rules=old.plan.rules),
        replace(p, sample=old.inputs.spec.sample),
        replace(p, sample=p.rules.study),
        replace(p, sample=old.custody.owner),
        replace(p, previous=replace(old, criteria=old.criteria[:-1])),
        replace(p, previous=replace(old, material=old.material + b" ")),
    ):
        with pytest.raises(ValueError):
            bad.build()
    for field in ("control_config", "candidate_config", "review_protocol"):
        changed = p.rules.model_copy(update={field: digest("different")})
        with pytest.raises(ValueError):
            replace(p, rules=changed).build()


def test_both_arms_require_exact_new_receipts(request_case: Projection) -> None:
    p = request_case
    first, second, *rest = p.uses
    for invalid in (p.uses[1:], p.uses[::-1], (*p.uses, first)):
        with pytest.raises(ValueError):
            replace(p, uses=invalid).build()
    differences: tuple[dict[str, object], ...] = (
        {"revoked": True},
        {"valid_until": p.deadline},
        {"record": digest("wrong-record")},
        {"key": second.key},
        {"candidate": frozenset({"review"})},
        {"control": frozenset({"retain", "review"})},
        {"license_sha256": "0" * 64},
        {"license_sha256": second.license_sha256},
        {"license_sha256": p.previous.custody.evidence[0].license_sha256},
    )
    for difference in differences:
        wrong = first.model_copy(update=difference)
        with pytest.raises(ValueError):
            replace(p, uses=(wrong, second, *rest)).build()
