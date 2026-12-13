"""A shared upstream produces one evidence denominator before any control output."""

from __future__ import annotations

import asyncio
import json
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    common_key,
    shared,
)
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
    Rubric,
    Strategic,
)
from game_market_intel.services.experiment_comparison import compare

if TYPE_CHECKING:
    from test_experiment_comparison import prepared, upstream
else:
    from tests.unit.test_experiment_comparison import prepared, upstream


@dataclass(frozen=True)
class Case:
    root: Root
    strategy: Strategic
    source: Prepared
    approval: inv.Approval
    now: datetime
    end: datetime

    def capture(self, expected: str) -> Rubric:
        record = inv.inventory(
            Need("inventory", digest("after upstream"), self.source),
            self.root,
            self.strategy,
            self.approval,
            expected=expected,
            batch=self.root.intake.lookup.order,
            at=self.now,
            deadline=self.end,
        )
        result = Rubric.model_validate_json(record.payload)
        assert result.pack() == record.payload and record.proof == result.key
        return result


def draft(
    root: Root, need: Need, strategy: Strategic, end: datetime
) -> tuple[Prepared, tuple[Link, ...]]:
    first, second, original = upstream(root)
    assert original == need.source
    flow = shared(
        root.collection,
        strategy.data,
        (first, second),
        expected_collection=root.collection.key,
        expected_strategy=strategy.data.key,
        deadline=end,
        synthetic=True,
    )
    step = next(flow)
    numeric = json.loads(step.packet.wire["input"])["numeric_catalog"]["facts"]
    price = next(f for f in numeric if f["meaning"] == "price")

    def words(value: str) -> dict[str, str]:
        return dict(en=value, zh_cn=value, zh_tw=value)

    finding = dict(
        finding_id="dated-offer",
        section="pricing_and_promotions",
        kind="analysis_judgement",
        text=words(price["marker"]),
        rationale=words("One dated offer."),
        limitations=words("No evidence of demand."),
        subject_ids=[price["subject_id"]],
        supports=[price["evidence_id"]],
        counterevidence=[],
        confidence="limited",
        condition=None,
        priority=None,
        validation_metric=None,
        stop_condition=None,
    )
    third = core.Answer(
        step.packet.fingerprint,
        "resp_draft",
        dict(findings=[finding], executive_finding_ids=["dated-offer"]),
    )
    with pytest.raises(StopIteration) as done:
        flow.send(third)
    source = done.value.value[0]
    assert isinstance(source, Prepared)
    links = tuple(
        Link.model_validate(
            dict(
                unit_id=x["unit_id"],
                depends_on=(),
                relation={"quotation": "testimony", "observation": "observation"}.get(
                    x["classification"], "interpretation"
                ),
            )
        )
        for x in source.packet["units"]
    )
    return source, links


def sample(monkeypatch: pytest.MonkeyPatch) -> Case:
    run, need, root, mock, _ = prepared(monkeypatch)
    strategy = asyncio.run(compare(run, need, root, (), mock))
    end = run.worker.bridge.registration.order.closes
    source, links = draft(root, need, strategy, end)
    graph = source.compile(links)
    evidence = tuple(
        EvidenceUse.model_validate(
            dict(
                key=f.evidence,
                record=f.record_sha256,
                license_sha256=digest(["fixture", f.record_sha256]),
                control=frozenset(["display", "review", "export", "retain"]),
                candidate=frozenset(["display", "review", "export", "retain"]),
                valid_until=end + timedelta(days=1),
                revoked=False,
            )
        )
        for f in graph.facts
    )
    approval = inv.Approval(
        version="evidence-inventory-v1",
        policy=inv.POLICY,
        denominator=inv.denominator(inv.questions(graph, source)[0]),
        batch=root.intake.lookup.order,
        rights=root.selected.evidence_rights,
        collection=root.collection.key,
        strategy=strategy.data.key,
        common=common_key(source, links),
        head=digest("after upstream"),
        links=links,
        evidence=evidence,
    )
    return Case(root, strategy, source, approval, mock.provider.at, end)


def test_shared_evidence_precedes_both_arms(monkeypatch: pytest.MonkeyPatch) -> None:
    case = sample(monkeypatch)
    a = case.approval
    rubric = case.capture(a.key)
    graph = case.source.compile(a.links)
    units = rubric.prior.inventory
    by_dimension = Counter(u.dimension for u in units)
    assert len(by_dimension) == 6 and by_dimension["feedback"] == 17
    assert len(graph.facts) == 29 and len(graph.claims) == 34
    # A repeated reference to one observation is grouped. Matching amounts
    # at different stores remain two independent obligations.
    assert len(units) == 39 and rubric.criteria.count(inv.PRICE) == 2
    offers = {
        fact.store: (fact.amount, len(group), {f.evidence for f in group})
        for group in inv.groups(graph, case.source)
        for fact in group
        if fact.store
    }
    assert set(offers) == {"Steam", "GOG"} and offers["Steam"][0] == offers["GOG"][0]
    assert offers["Steam"][1] == 2 and offers["GOG"][1] == 1
    assert {
        frozenset(u.supporting) for u in units if u.criterion == digest(inv.PRICE)
    } == {frozenset(row[2]) for row in offers.values()}
    assert set(f.evidence for f in graph.facts) == {
        i for u in units if u.dimension in ("fact", "feedback") for i in u.supporting
    }
    assert case.capture(a.key) == rubric
    with pytest.raises(ValueError):
        case.capture(digest("self approval"))
    for field in (
        "head",
        "rights",
        "strategy",
        "collection",
        "common",
        "batch",
        "policy",
    ):
        changed = a.model_copy(update={field: digest("other")})
        with pytest.raises(ValueError):
            replace(case, approval=changed).capture(changed.key)


def test_unilateral_or_revoked_permissions_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = sample(monkeypatch)
    a = case.approval
    first, *rest = a.evidence
    for edit in (
        {"control": frozenset({"export"})},
        {"candidate": frozenset({"retain"})},
        {"revoked": True},
        {"valid_until": case.end},
        {"record": digest("different")},
    ):
        changed = a.model_copy(
            update={"evidence": (first.model_copy(update=edit), *rest)}
        )
        with pytest.raises(ValueError):
            replace(case, approval=changed).capture(changed.key)
    for rows in (tuple(rest), (first, *a.evidence)):
        changed = a.model_copy(update={"evidence": rows})
        with pytest.raises(ValueError):
            replace(case, approval=changed).capture(changed.key)
