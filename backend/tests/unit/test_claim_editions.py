"""Synthetic regression cases for the restricted claim compiler and saved reader."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from game_market_intel.publication.study_reading import (
    StudyReading,
    as_publication,
    project_reading,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import claim_review as review
from game_market_intel.research_reports.quality_pair.claim_editions import (
    Final,
    publish,
    targets_for,
)
from game_market_intel.research_reports.quality_pair.claim_graph import (
    UNMEASURED,
    Graph,
    Link,
    compile_graph,
)
from game_market_intel.research_reports.quality_pair.claim_revision import (
    Followup,
    SecondLook,
    finish,
    inspect_content,
    repair_request,
    revise_content,
)
from game_market_intel.research_reports.quality_pair.content import (
    ContentChanges,
    Row,
    claim_unit,
    edition,
    source_record,
)
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_protocol import Spec
from game_market_intel.research_reports.quality_pair.experiment_replay import replay
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.report_language import ReportLanguage

RAW = (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
ORIGINAL = JointReportExport.model_validate_json(RAW)
SHA = sha256(RAW).hexdigest()


def example() -> tuple[Row, tuple[Link, ...]]:
    report = ORIGINAL.report
    sources = {s.source_id: s for s in report.source_records}
    catalog = {f.fact_id: f for f in report.structured_facts}
    offers = [c for c in report.report_claims if catalog[c.fact_ids[0]].kind == "offer"]
    players = [c for c in report.report_claims if c.classification == "quotation"][:2]
    units = [claim_unit(c) for c in offers + players]
    refs = {r for u in units for r in u["support"]}
    evidence = {
        r: source_record(catalog[r], sources[catalog[r].source_id]) for r in refs
    }
    links = [
        Link(unit_id=c.claim_id, relation="observation", depends_on=()) for c in offers
    ]
    links.extend(
        Link(unit_id=c.claim_id, relation="testimony", depends_on=()) for c in players
    )
    for name, text in (
        ("clarity", "Tactical options appear legible in one account."),
        ("progress", "One player links choices with progression."),
        ("conclusion", "Tactical options appear legible in one account."),
        ("next", "Test whether players can identify their options."),
    ):
        fields = dict(
            text=text,
            rationale="One player mentions clear tactical choices.",
            limitations="A small sample cannot establish prevalence.",
        )
        if name == "next":
            fields.update(
                condition="Before rollout",
                validation_metric="Recall",
                stop_condition="Stop if recall falls",
                priority="medium",
            )
        units.append(
            dict(
                unit_id=name,
                draft=fields,
                section="executive_summary" if name == "conclusion" else "strengths",
                classification="recommendation"
                if name == "next"
                else "analysis_judgement",
                subject_ids=["subject-0"],
                confidence="limited",
                support=list(players[0].fact_ids),
                contrary=list(players[1].fact_ids),
            )
        )
        links.append(
            Link(
                unit_id=name,
                relation="action" if name == "next" else "interpretation",
                depends_on=("clarity",) if name == "next" else (),
            )
        )
    return edition(
        subject=report.research_object.title,
        units=units,
        evidence=evidence,
        input_set_sha256=SHA,
    ), tuple(links)


def ballot(
    graph: Graph,
    packet: Row,
    keys: tuple[str, ...],
    lang: ReportLanguage | None = None,
    readings: tuple[review.Reading, ...] = (),
) -> review.Review:
    rows = {r.unit_id: r for r in readings}
    decisions = []
    for key in keys:
        c = graph.index[key]
        checks = []
        for ref in c.refs:
            text = packet["evidence"][ref]["statement"]
            checks.append(
                review.SourceCheck(
                    evidence=ref,
                    role="support" if ref in c.supports else "contrary",
                    start=0,
                    end=len(text),
                    span_sha256=digest(text),
                )
            )
        target = rows[key].fields if lang else c.fields
        grades = tuple(
            review.FieldCheck(
                field=a.field,
                source_sha256=digest(a.text),
                reading_sha256=digest(b.text),
                meaning="kept",
                attribution="accurate",
                limits="intact",
                figures="exact",
            )
            for a, b in zip(c.fields, target, strict=True)
        )
        decisions.append(
            review.Decision(
                unit_id=key,
                version=c.version,
                action="accept",
                relation=c.link.relation,
                explanation="Bound fixture.",
                fields=grades,
                checked=tuple(checks),
                shared_objection=False,
                counterevidence="accounted" if c.contradicts else "none",
            )
        )
    return review.Review(
        graph_sha256=graph.sha256,
        language=lang,
        material_sha256=review.material(graph, lang, keys, readings),
        decisions=tuple(decisions),
    )


def sample() -> tuple[Row, tuple[Link, ...], Graph, review.Review, tuple[Final, ...]]:
    packet, links = example()
    graph = compile_graph(ORIGINAL, SHA, packet, links)
    shared = ballot(graph, packet, tuple(graph.index))
    keys = targets_for(graph, ())
    finals = []
    for lang in LOCALE:
        prose: Row = {}
        for c in graph.claims:
            if c.classification == "quotation":
                prose[c.key] = (
                    c.fields[0].text
                    if lang == "en"
                    else (
                        "合成样本描述清晰的战术选择和进展 "
                        if lang == "zh-CN"
                        else "合成樣本描述清晰的戰術選擇和進展 "
                    )
                    + c.fields[0].text[-1]
                )
            elif c.classification != "observation":
                translations = {
                    "Tactical options appear legible in one account.": (
                        "一名玩家认为战术选择清晰。",
                        "一名玩家認為戰術選擇清晰。",
                    ),
                    "One player links choices with progression.": (
                        "一名玩家将选择与进展联系起来。",
                        "一名玩家將選擇與進展聯繫起來。",
                    ),
                    "Test whether players can identify their options.": (
                        "测试玩家能否辨认各项选择。",
                        "測試玩家能否辨認各項選擇。",
                    ),
                    "One player mentions clear tactical choices.": (
                        "一名玩家提到战术选择清晰。",
                        "一名玩家提到戰術選擇清晰。",
                    ),
                    "A small sample cannot establish prevalence.": (
                        "样本太小，无法推断普遍程度。",
                        "樣本太小，無法推斷普遍程度。",
                    ),
                    "Before rollout": ("推出前", "推出前"),
                    "Recall": ("回忆率", "回憶率"),
                    "Stop if recall falls": ("回忆率下降时停止", "回憶率下降時停止"),
                    "medium": ("medium", "medium"),
                }
                prose[c.key] = {
                    f.field: f.text
                    if lang == "en"
                    else translations[f.text][int(lang == "zh-TW")]
                    for f in c.fields
                }
        rows = review.realize(ORIGINAL, graph, packet, lang, prose, keys)
        finals.append(Final(lang, rows, ballot(graph, packet, keys, lang, rows)))
    return packet, links, graph, shared, tuple(finals)


def change(ball: review.Review, key: str, **changes: object) -> review.Review:
    votes = tuple(
        v.model_copy(update=changes) if v.unit_id == key else v for v in ball.decisions
    )
    assert votes != ball.decisions
    return ball.model_copy(update={"decisions": votes})


def test_distinct_claims_summary_and_store_snapshots_reach_the_same_reader() -> None:
    packet, links, graph, shared, finals = sample()
    result = publish(RAW, packet, links, shared, finals)
    assert result.state == "complete" and len(result.readings) == 3
    assert {f.store for f in graph.facts if f.store} == {"GOG", "Steam"}
    assert all(
        f.currency == "USD"
        and f.region == "US"
        and f.amount
        and f.observed
        and f.detail_sha256
        for f in graph.facts
        if f.store
    )
    assert sum(p["action"] == "duplicate" for p in result.locations.values()) == 2
    for key, p in result.locations.items():
        if p["action"] == "duplicate":
            assert result.locations[p["retained"]]["action"] == "retain"
            assert graph.index[key].section == "executive_summary"
    for r in result.readings:
        paras = {p.unit_id: p for s in r.sections for p in s.paragraphs}
        assert {"clarity", "progress", "next", "conclusion"} <= paras.keys()
        assert paras["clarity"].opposing == graph.index["clarity"].contradicts
        doc = as_publication(RAW, ORIGINAL, r, ORIGINAL.report.generated_at)
        gog = next(p for p in paras.values() if "GOG" in p.credit)
        assert "US" in gog.credit and "USD" in gog.text
        assert any(
            b.label == gog.credit
            and b.references == gog.supporting
            and b.text == gog.text
            for s in doc.sections
            for b in s.blocks
        )
        assert {e.key for e in r.evidence} == packet["evidence"].keys()


@pytest.mark.parametrize(
    "action", ["unsupported", "omit", "exclude", "revise", "duplicate"]
)
def test_one_language_cannot_delete_feedback_or_the_only_retained_offer(
    action: str,
) -> None:
    packet, links, graph, shared, finals = sample()
    target = finals[-1]
    for key in (
        next(r.unit_id for r in target.readings if "GOG" in r.credit),
        next(c.key for c in graph.claims if c.classification == "quotation"),
    ):
        altered = replace(target, review=change(target.review, key, action=action))
        result = publish(RAW, packet, links, shared, (*finals[:2], altered))
        assert result.state == "partial" and len(result.issues) == 1
        assert result.issues[0].route == (
            "shared" if action == "unsupported" else "language"
        )
        assert result.locations[key]["causes"] == [result.issues[0].decision_sha256]
        assert all(
            key != p.unit_id
            for r in result.readings
            for s in r.sections
            for p in s.paragraphs
        )
    assert publish(RAW, packet, links, shared, finals).state == "complete"


@pytest.mark.parametrize("grade", ["limits", "attribution", "meaning", "figures"])
def test_formally_complete_citations_cannot_overrule_a_field_loss(grade: str) -> None:
    packet, links, graph, shared, finals = sample()
    target = finals[0]
    vote = next(v for v in target.review.decisions if v.unit_id == "clarity")
    fields = list(vote.fields)
    fields[1] = fields[1].model_copy(
        update={grade: "lost" if grade == "limits" else "missing"}
    )
    failed = replace(
        target, review=change(target.review, "clarity", fields=tuple(fields))
    )
    result = publish(RAW, packet, links, shared, (failed, *finals[1:]))
    assert result.state == "partial" and result.issues[0].reason == "field_loss"
    assert {k for k, p in result.locations.items() if p["action"] == "exclude"} == {
        "clarity",
        "next",
    }
    assert "next" in graph.affected(
        evidence=frozenset(graph.index["clarity"].contradicts)
    )


@pytest.mark.parametrize("relation", sorted(UNMEASURED))
def test_profile_does_not_measure_a_market_relationship(relation: str) -> None:
    packet, links = example()
    changed = tuple(
        Link.model_validate({**link.model_dump(), "relation": relation})
        if link.unit_id == "clarity"
        else link
        for link in links
    )
    graph = compile_graph(ORIGINAL, SHA, packet, changed)
    keys = tuple(graph.index)
    issues = review.assess(graph, packet["evidence"], keys, ballot(graph, packet, keys))
    assert [i.route for i in issues] == ["exclude"]
    assert not set(targets_for(graph, issues)) & {"next", "clarity"}


def test_reject_cycles_stale_ballots_role_swaps_and_tampered_store_credits() -> None:
    packet, links, graph, shared, finals = sample()
    cycle = tuple(
        link.model_copy(update={"depends_on": ("next",)})
        if link.unit_id == "clarity"
        else link
        for link in links
    )
    with pytest.raises(ValueError, match="Circular"):
        compile_graph(ORIGINAL, SHA, packet, cycle)
    row = next(v for v in shared.decisions if v.unit_id == "clarity")
    wrong = row.checked[1].model_copy(update={"role": "support"})
    with pytest.raises(ValueError, match="different role"):
        publish(
            RAW,
            packet,
            links,
            change(shared, "clarity", checked=(row.checked[0], wrong)),
            finals,
        )
    rows = tuple(
        r.model_copy(update={"credit": "Steam"}) if "GOG" in r.credit else r
        for r in finals[0].readings
    )
    with pytest.raises(ValueError, match="authorized projection"):
        publish(
            RAW, packet, links, shared, (replace(finals[0], readings=rows), *finals[1:])
        )
    revision = deepcopy(packet)
    del revision["edition_sha256"]
    revision["units"][-4]["draft"]["text"] = "One person notes tactical clarity."
    amended = edition(parent=graph.sha256, **revision)
    updated = compile_graph(ORIGINAL, SHA, amended, links, previous=graph)
    assert updated.parent == graph.sha256
    assert {
        k for k, c in updated.index.items() if c.version != graph.index[k].version
    } == {"clarity", "next"}
    with pytest.raises(ValueError, match="revision"):
        publish(RAW, amended, links, shared, finals, previous=graph)
    assert graph == publish(RAW, packet, links, shared, finals).graph


def test_shared_dispute_requires_a_separate_ruling_and_language_review() -> None:
    packet, links, graph, shared, finals = sample()
    accepted = inspect_content(RAW, packet, links, shared)
    tw = finals[-1]
    key = next(r.unit_id for r in tw.readings if "GOG" in r.credit)
    disputed = replace(tw, review=change(tw.review, key, action="unsupported"))
    first = (*finals[:2], disputed)
    before = finish(RAW, accepted, first)
    assert before.first_visible is before.raw and before.raw.state == "partial"
    with pytest.raises(ValueError, match="authorized"):
        finish(RAW, accepted, first, corrections=(tw,))
    appeal = SecondLook(before.raw.proof_sha256, ballot(graph, packet, (key,)))
    with pytest.raises(ValueError, match="adjudication"):
        finish(RAW, accepted, first, adjudication=replace(appeal, objection_sha256=SHA))
    with pytest.raises(ValueError, match="once"):
        finish(RAW, accepted, first, adjudication=appeal, corrections=(tw, tw))
    outcome = finish(RAW, accepted, first, adjudication=appeal, corrections=(tw,))
    assert outcome.raw.state == "partial"
    assert outcome.automatic and outcome.automatic.state == "complete"
    assert outcome.first_visible is outcome.automatic
    prior, second = Followup(before.trace_sha256, outcome).separate(before)
    assert prior.state == "partial" and second.state == "complete"
    assert outcome.trace_sha256 != before.trace_sha256
    with pytest.raises(ValueError, match="Unbound"):
        Followup(SHA, outcome).separate(before)


def test_mutual_duplicate_votes_and_quote_withdrawal_get_one_shared_recheck() -> None:
    packet, links, graph, shared, _ = sample()
    winner = next(k for k, v in graph.destinations().items() if k != v)
    target = graph.destinations()[winner]
    player = next(c.key for c in graph.claims if c.classification == "quotation")
    failed = change(shared, winner, action="duplicate")
    failed = change(failed, target, action="duplicate")
    failed = change(failed, player, action="omit")
    first = inspect_content(RAW, packet, links, failed)
    request = repair_request(first)
    assert request and set(request["decisions"]) == {winner, target, player}
    edits = ContentChanges.model_validate(
        dict(
            edition_sha256=request["edition_sha256"],
            changes=[
                dict(
                    unit_id=k,
                    replacement="Invented quote" if k == player else None,
                    fields=None,
                )
                for k in request["decisions"]
            ],
        )
    )
    fixed = material()
    draft: Row = {"findings": []}
    revised = revise_content(first, edits, draft, fixed.captured, fixed.now)
    assert revised["units"] == packet["units"]
    updated = compile_graph(ORIGINAL, SHA, revised, links, previous=graph)
    again = inspect_content(
        RAW,
        revised,
        links,
        ballot(updated, revised, tuple(updated.index)),
        previous=graph,
    )
    assert not again.issues and player in again.retained
    assert target in again.retained and winner not in again.retained
    with pytest.raises(ValueError, match="remaining"):
        revise_content(again, edits, draft, fixed.captured, fixed.now)


def test_no_unreviewed_number_or_sibling_repair() -> None:
    packet, links, graph, shared, finals = sample()
    accepted = inspect_content(RAW, packet, links, shared)
    en = finals[0]
    player = next(c.key for c in graph.claims if c.classification == "quotation")
    prose = {r.unit_id: r.draft for r in en.readings if not r.deterministic}
    prose[player] = "This player described 999 distinct choices."
    rows = review.realize(ORIGINAL, graph, packet, "en", prose, accepted.retained)
    forged = Final("en", rows, ballot(graph, packet, accepted.retained, "en", rows))
    before = (forged, *finals[1:])
    withheld = finish(RAW, accepted, before)
    assert [i.reason for i in withheld.raw.issues] == ["field_loss"]
    sibling = replace(en, review=change(en.review, "progress", explanation="Changed."))
    with pytest.raises(ValueError, match="exceeds"):
        finish(RAW, accepted, before, corrections=(sibling,))
    repaired = finish(RAW, accepted, before, corrections=(en,))
    assert repaired.automatic is not None and repaired.automatic.state == "complete"


def paired(
    packet: Row, graph: Graph, finals: tuple[Final, ...]
) -> tuple[Spec, tuple[StudyReading, ...]]:
    """Only synthetic saved passages. Never rebuild a hosted baseline."""
    units = {u["unit_id"]: u for u in packet["units"]}
    references = []
    for f in finals:
        readings = [
            dict(
                unit_id=r.unit_id,
                reading=r.draft,
                reader_visible_source_credit=r.credit,
                fact_ids=units[r.unit_id]["support"] + units[r.unit_id]["contrary"],
            )
            for r in f.readings
            if r.unit_id.startswith("claim-")
        ]
        assert readings
        arm = edition(language=f.language, units=readings)
        references.append(
            project_reading(
                ORIGINAL,
                SHA,
                "baseline",
                f.language,
                {"baseline": {f.language: arm}},
                {},
                units,
                packet["evidence"],
                study_root=digest("synthetic-baseline"),
            )
        )
    en, cn, tw = (digest(r.model_dump(mode="json")) for r in references)
    return Spec(
        protocol="fixed-input-v1",
        workflow="claim-editions-v1",
        executor="restricted-replay-v1",
        study=uuid4(),
        sample=uuid4(),
        report_id=ORIGINAL.report.report_id,
        original_sha256=SHA,
        evidence_sha256=digest(packet["evidence"]),
        graph_sha256=graph.sha256,
        upstream=(digest("fixture-extract"), digest("synthesis"), digest("strategy")),
        baseline=(en, cn, tw),
    ), tuple(references)


def test_replay_authenticates_saved_artifacts_and_unresolved_objections() -> None:
    packet, links, graph, shared, finals = sample()
    first = inspect_content(RAW, packet, links, shared)
    spec, base = paired(packet, graph, finals)
    complete = replay(RAW, spec, first, base, spec.upstream, finals)
    assert len(complete.editions) == 6
    assert sum(s is not None for s in complete.steps) == 7
    with pytest.raises(ValueError, match="changed"):
        replay(RAW, spec, first, base[::-1], spec.upstream, finals)
    with pytest.raises(ValueError, match="changed"):
        replay(RAW + b" ", spec, first, base, spec.upstream, finals)
    with pytest.raises(ValueError, match="changed"):
        replay(RAW, spec, first, base, (digest("unbound"), *spec.upstream[1:]), finals)
    tw = finals[-1]
    key = next(r.unit_id for r in tw.readings if "GOG" in r.credit)
    dispute = replace(tw, review=change(tw.review, key, action="unsupported"))
    challenged = (*finals[:2], dispute)
    initial = finish(RAW, first, challenged)
    with pytest.raises(ValueError, match="adjudication"):
        replay(RAW, spec, first, base, spec.upstream, challenged)
    check = ballot(graph, packet, (key,))
    rejected = change(check, key, action="unsupported")
    partial = replay(
        RAW,
        spec,
        first,
        base,
        spec.upstream,
        challenged,
        adjudication=SecondLook(initial.raw.proof_sha256, rejected),
    )
    assert partial.delivery.raw.state == "partial"
    assert partial.steps[9] and partial.steps[9].decision == "returned"
    assert not any(partial.steps[10:])
    assert partial.editions[:3] == complete.editions[:3]
    assert partial.editions[3:] != complete.editions[3:]
    restored = replay(
        RAW,
        spec,
        first,
        base,
        spec.upstream,
        challenged,
        adjudication=SecondLook(initial.raw.proof_sha256, check),
        corrections=(tw,),
    )
    assert all(restored.steps[-2:])
    assert restored.delivery.raw.state == "partial"
    assert restored.delivery.first_visible == complete.delivery.raw
    assert restored.delivery.trace_sha256 != complete.delivery.trace_sha256
