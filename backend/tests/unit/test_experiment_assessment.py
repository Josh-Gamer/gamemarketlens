"""Independent custody, anonymous ballots and expansion. Synthetic material only."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from fractions import Fraction
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Custody,
    EvidenceUse,
    Freeze,
    Rules,
    Unit,
    batch_risk,
    pricing,
)
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Declaration,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import MAXIMUM
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Audit,
    Ballot,
    Checks,
    Comparison,
    Mark,
    Marks,
    Pair,
    Ruling,
    Side,
    Stage,
    blind,
    blinded_reading,
    request_expansion,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_experiment_protocol import NOW, start
    from test_experiment_stream import independent, offers
else:
    from tests.unit.test_experiment_protocol import NOW, start
    from tests.unit.test_experiment_stream import independent, offers


def freeze(inputs: Inputs, owner: UUID, at: datetime) -> tuple[Freeze, Custody]:
    spec = inputs.spec
    declaration = Declaration.for_execution(inputs)
    rules = Rules(
        version="paired-assessment-v1",
        study=spec.study,
        control="a" * 40,
        candidate="b" * 40,
        control_config=digest("common + control"),
        candidate_config=digest("candidate settings"),
        review_protocol=digest("rubric"),
        quote=pricing(),
        max_seconds=10800,
        max_per_sample=3944512000,
    )
    sources = tuple(
        EvidenceUse(
            key=f.evidence,
            record=f.record_sha256,
            license_sha256=digest("synthetic permission"),
            control=frozenset({"review", "display", "export", "retain"}),
            candidate=frozenset({"review", "display", "export", "retain"}),
            valid_until=at + timedelta(days=1),
            revoked=False,
        )
        for f in inputs.graph().facts
    )
    receipt = Custody(
        owner=owner,
        subject=declaration.subject_sha256,
        original=spec.original_sha256,
        report_id=spec.report_id,
        upstream=spec.upstream,
        first_control=spec.baseline,
        control_commit=rules.control,
        control_config=rules.control_config,
        control_receipts=(
            digest("control review"),
            digest("en"),
            digest("cn"),
            digest("tw"),
        ),
        original_status="partial",
        original_scope=digest("scope"),
        excluded_inventory=digest("excluded"),
        evidence=sources,
        reserved_for_evaluation=True,
        candidate_seen=False,
    )
    units = (
        Unit(
            key="observation",
            dimension="fact",
            criterion=digest("qualifications"),
            supporting=(sources[0].key,),
            contrary=(),
            important=True,
        ),
        Unit(
            key="conclusion",
            dimension="judgment",
            criterion=digest("uncertainty"),
            supporting=(sources[1].key,),
            contrary=(sources[2].key,),
            important=False,
        ),
    )
    plan = Freeze(
        rules=rules,
        declaration=declaration,
        custody=receipt.key,
        at=at,
        deadline=at + timedelta(hours=4),
        inventory=units,
    )
    plan.verify(inputs, receipt, expected=plan.key, at=at)
    return plan, receipt


def test_receipts_are_not_permissions() -> None:
    inputs = independent()
    packet = blinded_reading(inputs.baseline[0], expected=inputs.spec.baseline[0])
    assert set(packet) == {"game_title", "language", "sections", "evidence"}
    with pytest.raises(ValueError):
        blinded_reading(inputs.baseline[0], expected=inputs.spec.baseline[1])
    prior, lease = start(uuid4())
    plan, receipt = freeze(inputs, lease.owner, NOW - timedelta(seconds=1))
    assert Custody.model_validate_json(receipt.model_dump_json()).key == receipt.key
    grant = prior.grant.model_copy(update={"spec_sha256": inputs.spec.root})
    plan.check_grant(receipt, grant, NOW)
    for changes in (
        {"owner": uuid4()},
        {"revoked": NOW},
        {"opened": plan.at},
        {"deadline": plan.deadline + timedelta(seconds=1)},
    ):
        with pytest.raises(ValueError):
            plan.check_grant(receipt, grant.model_copy(update=changes), NOW)
    # Even resealing a changed inventory cannot manufacture joint eligibility.
    first, *other = receipt.evidence
    for change in (
        dict(valid_until=plan.deadline),
        dict(revoked=True),
        dict(control=frozenset({"review", "export", "retain"})),
        dict(candidate=frozenset({"review", "display", "retain"})),
        dict(record=digest("wrong")),
    ):
        updated = receipt.model_copy(
            update={"evidence": (first.model_copy(update=change), *other)}
        )
        changed = plan.model_copy(update={"custody": updated.key})
        with pytest.raises(ValueError):
            changed.verify(inputs, updated, expected=changed.key, at=NOW)
    for patch in (
        dict(candidate_seen=True),
        dict(control_commit="d" * 40),
        dict(upstream=receipt.upstream[::-1]),
        dict(first_control=receipt.first_control[::-1]),
        dict(evidence=receipt.evidence[:-1]),
    ):
        updated = receipt.model_copy(update=patch)
        changed = plan.model_copy(update={"custody": updated.key})
        with pytest.raises(ValueError):
            changed.verify(inputs, updated, expected=changed.key, at=NOW)
    with pytest.raises(ValueError):
        plan.verify(inputs, receipt, expected=plan.key, at=plan.deadline)
    changed = plan.model_copy(update={"inventory": plan.inventory[:-1]})
    with pytest.raises(ValueError):
        changed.verify(inputs, receipt, expected=plan.key, at=NOW)
    with pytest.raises(ValueError):
        Rules.model_validate({**plan.rules.model_dump(), "quote": digest("other")})


def grade(points: int) -> Marks:
    return Marks(
        outcome="delivered",
        items=(
            Mark(
                unit="observation",
                points=2,
                retained=True,
                errors=(),
                rationale=digest("placement"),
            ),
            Mark(
                unit="conclusion",
                points=points,
                retained=points > 0,
                errors=(),
                rationale=digest("meaning"),
            ),
        ),
    )


def vote(
    plan: Freeze,
    lang: ReportLanguage,
    who: str,
    *,
    stage: Stage = "first_visible",
    points: int = 2,
    reverse: bool = False,
) -> Audit:
    slot = blind(
        plan,
        lang,
        stage,
        digest(who),
        control=digest([lang, stage, "A"]),
        candidate=digest([lang, stage, "B"]),
    )
    left = slot.candidate == "left"
    preference: Side = "left" if left != reverse else "right"
    return Audit(
        slot,
        Ballot(
            presentation=slot.display.key,
            kind="human",
            independence=digest(["fixture", who]),
            left=grade(points if left else 1),
            right=grade(1 if left else points),
            preference=preference,
        ),
    )


def test_denominators_and_independent_disagreement() -> None:
    plan, _ = freeze(offers(), uuid4(), NOW)
    first = vote(plan, "en", "one")
    old, new, _ = first.read(plan)
    assert old.score == Fraction(3, 4) and new.score == 1
    assert ("feedback", 0, 0) in new.dimensions
    with pytest.raises(ValueError):
        Marks(outcome="partial", items=grade(1).items[:1]).scores(plan, "raw")
    missing = Marks(outcome="missing", items=()).scores(plan, "first_visible")
    assert missing.score == 0 and missing.denominator == 4
    absent = Marks(outcome="not_applicable", items=())
    assert absent.scores(plan, "repair").score is None
    with pytest.raises(ValueError):
        absent.scores(plan, "first_visible")
    second = vote(plan, "en", "two", points=1, reverse=True)
    judge = vote(plan, "en", "three")
    with pytest.raises(ValueError):
        Pair(first, second).read(plan)
    ruling = Ruling(
        (first.ballot.key, second.ballot.key), judge, digest("review notes")
    )
    assert Pair(first, second, ruling).read(plan) == (old, new, True)
    with pytest.raises(ValueError):
        Pair(first, second, replace(ruling, adjudicator=first)).read(plan)
    automatic = replace(
        second, ballot=second.ballot.model_copy(update={"kind": "automatic"})
    )
    for bad in (
        first,
        automatic,
        vote(plan, "zh-TW", "two"),
        vote(plan, "en", "two", stage="repair"),
    ):
        with pytest.raises(ValueError):
            Pair(first, bad).read(plan)


def comparison(plan: Freeze) -> Comparison:
    a, b, c = (
        Pair(vote(plan, lang, "one"), vote(plan, lang, "two")) for lang in LOCALE
    )
    return Comparison(
        plan,
        (a, b, c),
        Checks(
            freeze=plan.key,
            control_first=(
                a.first.assignment.editions[1],
                b.first.assignment.editions[1],
                c.first.assignment.editions[1],
            ),
            candidate_first=(
                a.first.assignment.editions[0],
                b.first.assignment.editions[0],
                c.first.assignment.editions[0],
            ),
            ledger_audit=digest("ledger"),
            custody_audit=digest("custody"),
            recovery_audit=digest("recovery"),
            security_audit=digest("access"),
            reading_audit=digest("reading"),
            all_clear=True,
            expected_citations=21,
            verified_citations=21,
            elapsed_ms=1000,
            actual_nano=5000,
            outstanding_nano=0,
        ),
    )


def test_judge_cannot_replace_agreed_units_or_hide_new_errors() -> None:
    plan, _ = freeze(offers(), uuid4(), NOW)
    first = vote(plan, "en", "one")
    second = vote(plan, "en", "two", points=1)
    judge = vote(plan, "en", "three")
    side = judge.assignment.candidate
    original = getattr(judge.ballot, side)
    agreed, disputed = original.items

    def adjudicate(mark: Mark) -> Pair:
        alternative = original.model_copy(update={"items": (mark, disputed)})
        third = replace(
            judge, ballot=judge.ballot.model_copy(update={side: alternative})
        )
        return Pair(
            first,
            second,
            Ruling(
                (first.ballot.key, second.ballot.key), third, digest("private reason")
            ),
        )

    downgraded = agreed.model_copy(update={"points": 1})
    assert adjudicate(downgraded).read(plan) == first.read(plan)
    issue = agreed.model_copy(
        update={"points": 0, "errors": ("fabrication",), "retained": False}
    )
    with pytest.raises(ValueError):
        adjudicate(issue).read(plan)
    with pytest.raises(ValueError):
        adjudicate(issue).scores_if_resolved(plan)
    unresolved = replace(adjudicate(issue), review_pending=True)
    assert unresolved.scores_if_resolved(plan) is None
    assert unresolved.ruling
    repeated = replace(unresolved.ruling, adjudicator=first)
    with pytest.raises(ValueError, match="repeated"):
        replace(unresolved, ruling=repeated).scores_if_resolved(plan)
    missing = replace(unresolved, ruling=None)
    with pytest.raises(ValueError, match="Missing"):
        missing.scores_if_resolved(plan)
    aligned = Pair(first, vote(plan, "en", "four"))
    assert aligned.read(plan) == first.read(plan)
    assert replace(aligned, relationship_reverse=True).read(plan)[2]


def test_primary_reviewers_cannot_split_a_language() -> None:
    plan, _ = freeze(offers(), uuid4(), NOW)
    trial = comparison(plan)
    en, cn, tw = trial.pairs
    new = vote(plan, "zh-CN", "substitute")
    split = replace(trial, pairs=(en, replace(cn, second=new), tw))
    assert not split.improved()


def test_all_pairs_and_languages_gate_expansion() -> None:
    first, _ = freeze(independent(), uuid4(), NOW)
    inputs = offers()
    spec = inputs.spec.model_copy(update={"study": first.rules.study})
    inputs = inputs.model_copy(
        update={
            "spec": spec,
            "lineage": digest([spec.root, "control-v1", "claim-editions-v1", None]),
        }
    )
    second, _ = freeze(inputs, uuid4(), NOW)
    a, b = comparison(first), comparison(second)
    frozen = (first.key, second.key)
    budget = 7889024000
    assert not request_expansion((a,), frozen=frozen, budget=budget)
    assert request_expansion((a, b), frozen=frozen, budget=budget)
    assert not request_expansion((b, a), frozen=frozen, budget=budget)
    with pytest.raises(ValueError):
        batch_risk((first, first), approved_nano=budget, prior_unresolved_nano=0)
    with pytest.raises(ValueError):
        batch_risk((first, second), approved_nano=budget, prior_unresolved_nano=1)
    for change in (
        dict(actual_nano=MAXIMUM + 1),
        dict(elapsed_ms=10800001),
        dict(verified_citations=20),
        dict(outstanding_nano=1),
        dict(all_clear=False),
    ):
        assert not replace(a, checks=a.checks.model_copy(update=change)).improved()
    en, cn, _ = a.pairs
    with pytest.raises(ValueError):
        mismatched = a.checks.model_copy(
            update={"control_first": a.checks.candidate_first}
        )
        replace(a, checks=mismatched).improved()
    tw = Pair(
        vote(first, "zh-TW", "one", points=0), vote(first, "zh-TW", "two", points=0)
    )
    assert not replace(a, pairs=(en, cn, tw)).improved()
    repair = Pair(
        vote(first, "zh-TW", "one", stage="repair"),
        vote(first, "zh-TW", "two", stage="repair"),
    )
    with pytest.raises(ValueError):
        replace(a, pairs=(en, cn, repair)).improved()
