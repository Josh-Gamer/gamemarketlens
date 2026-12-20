"""Synthetic end-to-end study with no provider identifiers from an IGDB lookup."""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair.claim_graph import Link, Relation
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    quote_key,
)
from game_market_intel.research_reports.quality_pair.experiment_blind import (
    Rating,
    Response,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_inventory import (
    questions,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    Receipt,
    SteamPanel,
    SteamReview,
    SteamSubject,
)
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.services import experiment_native as native
from game_market_intel.services.experiment_capabilities import Plan

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_rounds import _run
    from test_native_collection import AT, example, scenario
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_rounds import _run
    from tests.unit.test_native_collection import AT, example, scenario


def words(value: str) -> dict[str, str]:
    return dict(en=value, zh_cn=value, zh_tw=value)


def synthesis(packet: dict[str, Any], *, subjects: int = 4) -> dict[str, Any]:
    by_subject: dict[str, str] = {}
    for fact in packet["evidence"]:
        if fact["nature"] == "source_fact":
            by_subject.setdefault(fact["subject_id"], fact["evidence_id"])
    assert set(by_subject) == {f"subject-{i}" for i in range(subjects)}
    contrast = dict(
        finding_id="experience",
        section="pricing_and_promotions",
        kind="analysis_judgement",
        text=words("The selected listings give context for comparison."),
        rationale=words("Catalog features overlap."),
        limitations=words("Substitution remains unproven."),
        subject_ids=list(by_subject),
        supports=list(by_subject.values()),
        counterevidence=[],
        confidence="limited",
        condition=None,
        priority=None,
        validation_metric=None,
        stop_condition=None,
    )
    return dict(findings=[contrast], executive_finding_ids=["experience"])


def simulate(ask: Awaiting, *, subjects: int = 4) -> core.Answer:
    packet = json.loads(ask.packet.wire["input"])
    body: dict[str, Any]
    match ask.ordinal:
        case 1:
            body = dict(
                selected_fact_ids={f["fact_id"]: True for f in packet["facts"]},
                critic_selection=dict(high={}, low={}, opinion=None),
            )
        case 2:
            body = dict(
                primary_fact_ids={
                    f["fact_id"]: i == 0 for i, f in enumerate(packet["candidates"])
                }
            )
        case 3:
            body = synthesis(packet, subjects=subjects)
        case 4:
            proposal = packet["draft"]["findings"][0]
            body = dict(
                decisions=[
                    dict(
                        finding_id=proposal["finding_id"],
                        status="limited",
                        reason=words("Dated evidence."),
                        checked_evidence_ids=proposal["supports"],
                    )
                ],
                limitations=words("A selected sample."),
            )
        case _:
            assert 5 <= ask.ordinal <= 7
            body = dict(
                translations=[
                    dict(unit_id=row["unit_id"], text=row["original"])
                    for row in packet["translation_units"]
                ]
            )
    return core.Answer(ask.packet.fingerprint, f"resp_simulated_{ask.ordinal}", body)


def drive[T](
    flow: Generator[Awaiting, core.Answer, T], positions: range, *, subjects: int = 4
) -> tuple[T, tuple[core.Answer, ...]]:
    step = next(flow)
    answers = []
    with pytest.raises(StopIteration) as done:
        for ordinal in positions:
            assert step.ordinal == ordinal
            answers.append(simulate(step, subjects=subjects))
            step = flow.send(answers[-1])
    assert len(answers) == len(positions)
    return cast(T, done.value.value), tuple(answers)


def exercise(plan: Plan) -> SteamPanel:
    data, book, originals = example(plan)
    originals.require(plan, data, book, approved=plan.key, current=book.key, at=AT)
    saved, root = drive(
        data.root(expected=data.key, deadline=plan.closes, synthetic=True), range(1, 3)
    )
    custody = native.seal(
        plan, data, book, originals, saved, approved=plan.key, current=book.key, at=AT
    )
    restored = native.NativeCustody.model_validate_json(custody.model_dump_json())
    assert restored.key == custody.key and not restored.captured.all_profiles
    with pytest.raises(ValueError):
        restored.validate_original(saved, expected=custody.key, deadline=plan.closes)
    case = complete(
        data, restored, root, plan.closes, plan.batch, originals.catalog, AT, 4
    )
    scope = case.custody.original_scope
    rules = case.plan.rules
    slots = charges()
    batch = SteamReview(
        version="steam-review-v1",
        owner=plan.owner,
        rules=rules,
        approval=plan.approval,
        quote=quote_key(),
        selections=(
            SteamSubject(
                sample=plan.target.sample,
                target=plan.target.key,
                steam=plan.target.steam,
                scope=scope,
                evidence_rights=originals.catalog,
                unseen=digest("synthetic sample"),
            ),
        ),
        opens=plan.opens,
        closes=plan.closes,
        research_nano=sum(slots[:-18]),
        review_nano=sum(slots[-18:]),
        total_nano=sum(slots),
    )
    return SteamPanel(batch, (case,), (digest("A"), digest("B"), digest("C")), AT)


def complete(
    data: fresh.Collection,
    restored: fresh.StrategyCustody,
    root: tuple[core.Answer, ...],
    closes: datetime,
    batch: str,
    catalog: str,
    at: datetime,
    subjects: int,
) -> Case:
    (prepared, common), _ = drive(
        fresh.shared(
            data,
            restored,
            (root[0], root[1]),
            expected_collection=data.key,
            expected_strategy=restored.key,
            deadline=closes,
            synthetic=True,
        ),
        range(3, 4),
        subjects=subjects,
    )
    roles: dict[str, Relation] = {
        "observation": "observation",
        "quotation": "testimony",
        "analysis_judgement": "experience_contrast",
    }
    links = tuple(
        Link(unit_id=u["unit_id"], relation=roles[u["classification"]], depends_on=())
        for u in prepared.packet["units"]
    )
    graph = prepared.compile(links)
    assert any(len(c.subjects) == subjects for c in graph.claims)
    inventory, criteria = questions(graph, prepared)
    before = fresh.BeforeArms(
        version="before-arms-v1",
        batch=batch,
        collection=data.key,
        strategy=restored.key,
        common=fresh.common_key(prepared, links),
        at=at,
        deadline=closes,
        evidence=tuple(
            EvidenceUse(
                key=f.evidence,
                record=f.record_sha256,
                license_sha256=catalog,
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=at + timedelta(hours=1),
                revoked=False,
            )
            for f in graph.facts
        ),
        inventory=inventory,
    )
    inputs, control = drive(
        fresh.control(
            data,
            restored,
            links,
            common,
            expected_collection=data.key,
            expected_strategy=restored.key,
            deadline=closes,
            prior=before,
            expected_prior=before.key,
            expected_batch=batch,
            at=at,
            synthetic=True,
        ),
        range(4, 8),
        subjects=subjects,
    )
    assert inputs.spec.upstream == prepared.pins and inputs.graph() == graph
    assert inputs.canonical == prepared.canonical and inputs.packet == prepared.packet
    template, receipt = freeze(inputs, data.owner, at)
    scope = data.descriptor.scope.sha256
    receipt = receipt.model_copy(
        update=dict(
            original_scope=scope,
            evidence=before.evidence,
            control_receipts=tuple(
                digest([a.request_hash, a.response_id, a.value]) for a in control
            ),
        )
    )
    rules = template.rules.model_copy(update={"maximum_comparisons": 3})
    frozen = template.model_copy(
        update=dict(
            deadline=closes, inventory=inventory, custody=receipt.key, rules=rules
        )
    )
    frozen.verify(inputs, receipt, expected=frozen.key, at=at)
    material = _run(inputs, "clean")
    return Case(
        frozen, inputs, receipt, criteria, material, sha256(material).hexdigest()
    )


def ballot(body: str, disagree: bool) -> Response:
    view = json.loads(body)
    assert set(view) == {
        "packet",
        "language",
        "subject",
        "rubric",
        "evidence",
        "left",
        "right",
    }

    def rate(side: str) -> tuple[Rating, ...]:
        if not any(row["language"] == view["language"] for row in view[side]):
            return ()
        return tuple(
            Rating(
                code=item["id"],
                points=1 if i == 0 and disagree else 2,
                retained=True,
                errors=(),
                reason="Synthetic coverage check.",
            )
            for i, item in enumerate(view["rubric"])
        )

    return Response(
        packet=view["packet"],
        left=rate("left"),
        right=rate("right"),
        preference="tie",
        reason="Synthetic paired review.",
    )


def test_separate_arms_and_restricted_panel() -> None:
    panel = exercise(scenario())
    case = panel.cases[0]
    history: tuple[Receipt, ...] = ()
    for i in range(19):
        progress = panel.advance(history, expected=panel.key, at=AT)
        ask = progress.next_vote
        if not ask:
            break
        vote = ask.record(
            case.plan,
            ballot(ask.packet.body, i == 1),
            context=digest(["context", ask.key]),
            accounting=digest(["accounting", ask.key]),
            expected=ask.key,
        )
        history += (Receipt.model_validate_json(vote.model_dump_json()),)
    assert not progress.next_vote and len(history) == 13 and len(progress.skipped) == 5
    assert [r.language for r in progress.results] == ["en", "zh-CN", "zh-TW"] * 2
    for i, row in enumerate(progress.results):
        assert row.pair and (row.pair.ruling is not None) == (i == 0)
        first, second, _ = row.pair.read(case.plan)
        assert first.denominator == len(case.criteria) * 2
        assert second.denominator == (first.denominator if i < 3 else 0)
    with pytest.raises(ValueError):
        panel.advance((*history, history[0]), expected=panel.key, at=AT)
