"""Synthetic predecessors reconstructed from the standard choice objects."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.publication.study_reading import as_publication, project_reading
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import claim_review, core
from game_market_intel.research_reports.quality_pair.claim_editions import (
    Final,
    targets_for,
)
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.editions import (
    LOCALE,
    localized_fact_fields,
)
from game_market_intel.research_reports.quality_pair.experiment_input import (
    Reviews,
    reconstruct,
    reproduce,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import Spec
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
)
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import process

if TYPE_CHECKING:
    from test_claim_editions import ballot
else:
    from tests.unit.test_claim_editions import ballot


def replies() -> tuple[core.Answer, core.Answer, core.Answer]:
    fixed = material()
    flow = process(fixed.seed, fixed.captured, fixed.now, fixed.protocol)
    a = next(flow).packet
    ids = {
        r["fact_id"]: i < 48 for i, r in enumerate(json.loads(a.wire["input"])["facts"])
    }
    one = core.Answer(
        a.fingerprint,
        "resp_fixture_extraction",
        dict(
            selected_fact_ids=ids, critic_selection=dict(high={}, low={}, opinion=None)
        ),
    )
    b = flow.send(one).packet
    refs = {
        r["fact_id"]: i < 5
        for i, r in enumerate(json.loads(b.wire["input"])["candidates"])
    }
    two = core.Answer(
        b.fingerprint, "resp_fixture_synthesis", dict(primary_fact_ids=refs)
    )
    c = flow.send(two).packet
    numeric = json.loads(c.wire["input"])["numeric_catalog"]["facts"]
    price = next(item for item in numeric if item["meaning"] == "price")

    def words(en: str, cn: str, tw: str) -> Row:
        return dict(en=en, zh_cn=cn, zh_tw=tw)

    marker = price["marker"]
    finding = dict(
        finding_id="retained-price",
        section="pricing_and_promotions",
        kind="analysis_judgement",
        text=words(marker, marker, marker),
        rationale=words("A dated offer.", "一条有日期的报价。", "一條有日期的報價。"),
        limitations=words("No evidence of demand.", "无法说明需求。", "無法說明需求。"),
        subject_ids=[price["subject_id"]],
        supports=[price["evidence_id"]],
        counterevidence=[],
        confidence="limited",
        condition=None,
        priority=None,
        validation_metric=None,
        stop_condition=None,
    )
    three = core.Answer(
        c.fingerprint,
        "resp_fixture_strategy",
        dict(findings=[finding], executive_finding_ids=["retained-price"]),
    )
    assert flow.send(three).ordinal == 4
    flow.close()
    return one, two, three


def reconstructed_sample() -> FixedMaterial:
    fixed = material()
    answers = replies()
    first, second, third = answers
    shared = reconstruct(fixed, answers)
    assert len(set(shared.pins)) == 3
    links = tuple(
        Link.model_validate(
            dict(
                unit_id=u["unit_id"],
                depends_on=(),
                relation={"observation": "observation", "quotation": "testimony"}.get(
                    u["classification"], "interpretation"
                ),
            )
        )
        for u in shared.packet["units"]
    )
    graph = shared.compile(links)
    price = graph.index["retained-price"]
    assert price.confidence == "limited" and price.supports
    assert graph.original_sha256 == shared.bundle.base.scope.subjects[0].original_sha256
    assert len(shared.pins) == len(set(shared.pins)) == 3
    report = shared.original
    packet = shared.packet
    units = {u["unit_id"]: u for u in packet["units"]}
    keys = targets_for(graph, ())
    initial = ballot(graph, packet, tuple(graph.index))
    finals: list[Final] = []
    baseline = []
    offers = {f.evidence for f in graph.facts if f.store}
    # Identity text isolates the inventory and rendering checks from translation.
    for lang in LOCALE:
        typed = localized_fact_fields(report, lang)
        prose = {
            k: units[k]["draft"]
            for k in keys
            if k not in typed and not (set(graph.index[k].supports) & offers)
        }
        rows = claim_review.realize(report, graph, packet, lang, prose, keys)
        finals.append(Final(lang, rows, ballot(graph, packet, keys, lang, rows)))
        saved = edition(
            language=lang,
            units=[
                dict(
                    unit_id=r.unit_id,
                    reading=r.draft,
                    fact_ids=units[r.unit_id]["support"],
                    reader_visible_source_credit=r.credit,
                )
                for r in rows
                if r.unit_id.startswith("claim-")
            ],
        )
        baseline.append(
            project_reading(
                report,
                graph.original_sha256,
                "baseline",
                lang,
                {"baseline": {lang: saved}},
                {},
                units,
                packet["evidence"],
                study_root=digest("frozen-synthetic-control"),
            )
        )
    en, cn, tw = (digest(b.model_dump(mode="json")) for b in baseline)
    spec = Spec(
        protocol="fixed-input-v1",
        workflow="claim-editions-v1",
        executor="restricted-replay-v1",
        study=uuid4(),
        sample=uuid4(),
        report_id=report.report.report_id,
        original_sha256=graph.original_sha256,
        evidence_sha256=digest(packet["evidence"]),
        graph_sha256=graph.sha256,
        upstream=shared.pins,
        baseline=(en, cn, tw),
    )
    reviewed = Reviews(links, initial, tuple(finals))
    outcome = reproduce(spec, fixed, answers, tuple(baseline), reviewed)
    assert outcome.delivery.raw.state == "complete" and len(outcome.editions) == 6
    for reading in outcome.delivery.raw.readings:
        doc = as_publication(shared.canonical, report, reading, fixed.now)
        assert any(
            b.references == price.supports and b.text == price.fields[0].text
            for s in doc.sections
            for b in s.blocks
        )
    with pytest.raises(ValueError):
        reproduce(
            spec,
            fixed,
            (first, replace(second, response_id="resp_replaced"), third),
            tuple(baseline),
            reviewed,
        )
    assert (
        shared.canonical
        == core.report(fixed.seed, [first, second]).model_dump_json().encode()
    )
    with pytest.raises(ValueError, match="repeated"):
        reconstruct(
            fixed, (first, second, replace(third, response_id=first.response_id))
        )
    for wrong in (first, second):
        with pytest.raises(ValueError, match="strategic"):
            reconstruct(
                fixed, (first, second, replace(third, request_hash=wrong.request_hash))
            )
    english, simplified, traditional = baseline
    return FixedMaterial(
        canonical=shared.canonical,
        baseline=(english, simplified, traditional),
        result=outcome,
    )


def test_six_stage_input_uses_the_same_validated_first_three_results() -> None:
    assert reconstructed_sample().result.delivery.raw.state == "complete"
