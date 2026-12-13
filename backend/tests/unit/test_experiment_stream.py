"""Two independent arms and replies chosen only after a simulated dispatch."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.publication.study_reading import project_reading
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import (
    Link,
    compile_graph,
)
from game_market_intel.research_reports.quality_pair.content import edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.editions import (
    LOCALE,
    localized_fact_fields,
)
from game_market_intel.research_reports.quality_pair.experiment_control import (
    pair_inputs,
)
from game_market_intel.research_reports.quality_pair.experiment_input import reconstruct
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Declaration,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import Spec
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Request,
    Stream,
)
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import process

if TYPE_CHECKING:
    from test_claim_editions import ORIGINAL, RAW, SHA, ballot, change, example
    from test_experiment_input import replies
else:
    from tests.unit.test_claim_editions import (
        ORIGINAL,
        RAW,
        SHA,
        ballot,
        change,
        example,
    )
    from tests.unit.test_experiment_input import replies


def control() -> tuple[Answer, Answer, Answer, Answer]:
    fixed = material()
    upstream = replies()
    finding = upstream[2].value["findings"][0]
    words = finding["limitations"]
    decision = dict(
        finding_id=finding["finding_id"],
        status="limited",
        reason=words,
        checked_evidence_ids=finding["supports"],
    )
    flow = process(fixed.seed, fixed.captured, fixed.now, fixed.protocol)
    ask = next(flow)
    for reply in upstream:
        ask = flow.send(reply)
    review = Answer(
        ask.packet.fingerprint,
        "resp_control_review",
        dict(decisions=[decision], limitations=words),
    )
    ask = flow.send(review)
    answers = []
    for lang in LOCALE:
        units = json.loads(ask.packet.wire["input"])["translation_units"]
        values = [dict(unit_id=u["unit_id"], text=u["original"]) for u in units]
        item = Answer(
            ask.packet.fingerprint, "resp_control_" + lang, dict(translations=values)
        )
        answers.append(item)
        ask = flow.send(item)
    assert ask.ordinal == 8
    flow.close()
    en, cn, tw = answers
    return review, en, cn, tw


def independent() -> Inputs:
    fixed = material()
    common = replies()
    shared = reconstruct(fixed, common)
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
    return pair_inputs(fixed, common, control(), links, uuid4(), uuid4())


def offers() -> Inputs:
    # Second subject for the disputed-offer scenario. No candidate exists here.
    packet, links = example()
    graph = compile_graph(ORIGINAL, SHA, packet, links)
    units = {u["unit_id"]: u for u in packet["units"]}
    rows = []
    for lang in LOCALE:
        saved = edition(
            language=lang,
            units=[
                dict(
                    unit_id=k,
                    reading=u["draft"],
                    fact_ids=u["support"],
                    reader_visible_source_credit="",
                )
                for k, u in units.items()
                if k.startswith("claim-")
            ],
        )
        rows.append(
            project_reading(
                ORIGINAL,
                SHA,
                "baseline",
                lang,
                {"baseline": {lang: saved}},
                {},
                units,
                packet["evidence"],
                study_root=digest("isolated-offer-control"),
            )
        )
    en, cn, tw = rows
    one, two, three = (digest(row.model_dump(mode="json")) for row in rows)
    spec = Spec(
        protocol="fixed-input-v1",
        executor="restricted-execution-v1",
        workflow="claim-editions-v1",
        study=uuid4(),
        sample=uuid4(),
        report_id=ORIGINAL.report.report_id,
        original_sha256=SHA,
        evidence_sha256=digest(packet["evidence"]),
        graph_sha256=graph.sha256,
        upstream=(
            digest("offer-extraction"),
            digest("offer-report"),
            digest("offer-strategy"),
        ),
        baseline=(one, two, three),
    )
    return Inputs(
        spec=spec,
        canonical=RAW,
        packet=packet,
        links=links,
        baseline=(en, cn, tw),
        strategy=None,
        lineage=digest([spec.root, "control-v1", "claim-editions-v1", None]),
    )


def respond(stream: Stream, ask: Request, mode: str) -> str:
    """Simulated model. Its scenario is never passed to registration or the database."""
    p, lang = ask.slot.purpose, ask.slot.language
    if mode == "invalid" and p == "content_review":
        return "{}"
    if p == "content_revision":
        return json.dumps(
            dict(
                edition_sha256=ask.packet["edition_sha256"],
                changes=[
                    dict(unit_id=k, replacement=None, fields=None) for k in ask.targets
                ],
            )
        )
    if p in ("language", "language_revision"):
        assert lang
        typed = localized_fact_fields(stream.original, lang)
        offers = {f.evidence for f in ask.graph.facts if f.store}
        units = {u["unit_id"]: u for u in ask.packet["units"]}
        prose = {
            k: units[k]["draft"]
            for k in ask.targets
            if k not in typed and not set(ask.graph.index[k].supports) & offers
        }
        if mode == "number" and p == "language" and lang == "en":
            key = next(
                k for k in prose if ask.graph.index[k].classification == "quotation"
            )
            prose[key] = "This player described 999 distinct choices."
        return json.dumps(prose, ensure_ascii=False)
    review = ballot(ask.graph, ask.packet, ask.targets, lang, ask.readings)
    if p == "content_review" and mode == "shared":
        review = change(review, "retained-price", action="revise")
    if mode == "mixed":
        if p == "final_review" and lang == "zh-CN":
            key = next(r.unit_id for r in ask.readings if "GOG" in r.credit)
            review = change(review, key, action="unsupported")
        if (p == "final_review" and lang == "zh-TW") or p == "adjudication":
            review = change(review, "progress", action="unsupported")
    return review.model_dump_json()


def test_independent_controls_and_pins() -> None:
    prepared = independent()
    wire = prepared.model_dump_json()
    assert all(
        k not in wire
        for k in ('"first_visible":', '"decisions_by_slot":', '"publication":')
    )
    assert Declaration.for_execution(prepared).spec == prepared.spec
    answers = control()
    a, b, c, d = answers
    fixed = material()
    common = replies()
    for switched in ((a, c, b, d), (a, replace(b, response_id=a.response_id), c, d)):
        with pytest.raises(ValueError):
            pair_inputs(fixed, common, switched, prepared.links, uuid4(), uuid4())
    with pytest.raises(ValueError):
        Declaration.for_execution(
            prepared.model_copy(update={"baseline": prepared.baseline[::-1]})
        )
    changed = prepared.spec.model_copy(update={"upstream": common_pins(prepared)})
    with pytest.raises(ValueError):
        Declaration.for_execution(prepared.model_copy(update={"spec": changed}))
    assert prepared.spec.upstream == reconstruct(fixed, common).pins


def common_pins(data: Inputs) -> tuple[str, str, str]:
    first, second, third = data.spec.upstream
    return second, first, third


@pytest.mark.parametrize(
    ("mode", "count"),
    [("clean", 7), ("mixed", 10), ("number", 9), ("shared", 9), ("invalid", 1)],
)
def test_replies_drive_work(mode: str, count: int) -> None:
    inputs = offers() if mode in ("mixed", "number") else independent()
    record = Declaration.for_execution(inputs)
    stream = Stream(inputs)
    assert not stream.records
    while not stream.failed and len(stream.steps) < 16:
        ask = stream.request()
        if not ask:
            stream.skip()
            continue
        raw = respond(stream, ask, mode)
        observed = Observation(ordinal=ask.slot.ordinal, pin=ask.pin, body=raw)
        with pytest.raises(ValueError):
            stream.accept(observed.model_copy(update={"pin": "0" * 64}))
        stream.accept(observed)
    assert stream.failed == (mode == "invalid")
    assert len(stream.records) == count
    assert record == Declaration.for_execution(inputs)
    if mode == "mixed":
        assert [s is not None for s in stream.steps[10:]] == [
            False,
            False,
            True,
            True,
            False,
            False,
        ]
