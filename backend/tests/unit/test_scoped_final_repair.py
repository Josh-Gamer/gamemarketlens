"""Retain first decisions through local repair and independent recheck."""

import json
from collections.abc import Generator
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    blind_manifest,
    cohort_manifest,
    cohort_trial,
    final_repair,
    passage_vote,
    reading_preflight,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.workflow import Awaiting


def _original() -> JointReportExport:
    return JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )


def test_old_receipts_and_new_costs_do_not_share_a_graph() -> None:
    assert [n.ordinal for n in blind_manifest.NODES] == list(range(195, 209))
    assert sum(n.reserve for n in blind_manifest.NODES) == 3_377_528_000
    assert len(cohort_manifest.NODES) == 18
    sample = replace(cohort_manifest.OPENTTD, start=400, repair_language_finals=True)
    assert len({n.operation for n in sample.nodes}) == 12
    for i, lang in enumerate(LOCALE):
        rewrite, check = sample.nodes[6 + 2 * i : 8 + 2 * i]
        assert rewrite.language == check.language == lang
        assert (rewrite.gate, check.gate) == (403 + i, rewrite.ordinal)
        assert (rewrite.reserve, check.reserve) == (255_076_000, 242_788_000)


def test_script_questions_protect_literal_source_and_shared_glyphs() -> None:
    text = "没有地图，游戏很好玩。"
    row: Row = dict(support=["s"], contrary=[], draft=text)
    evidence = {"s": {"statement": text}}
    assert reading_preflight.script_checks(row, evidence, "zh-TW")
    assert not reading_preflight.script_checks(row, evidence, "zh-CN")
    assert not reading_preflight.script_checks(
        {**row, "draft": "山上有人。"}, evidence, "zh-TW"
    )
    assert not reading_preflight.script_checks(
        {**row, "reader_visible_source_credit": "一位 Steam 玩家的評論 · 原文"},
        evidence,
        "zh-TW",
    )
    original = deepcopy(row)
    proposed = reading_preflight.annotate(row, evidence, "zh-TW")
    assert proposed["draft"] == text and row == original
    assert reading_preflight.script_checks(
        {**row, "draft": "遊戲地圖"}, evidence, "zh-CN"
    )


def test_attribution_requires_one_source_and_exact_rights() -> None:
    original = _original()
    fact = original.report.structured_facts[0].model_copy(
        update=dict(stream="itad", model_eligible=True)
    )
    source = next(
        s for s in original.report.source_records if s.source_id == fact.source_id
    )
    second = fact.model_copy(
        update={"fact_id": "fact-112233445566", "source_id": "source-unknown"}
    )
    original = original.model_copy(
        update={
            "report": original.report.model_copy(
                update={"structured_facts": (fact, second)}
            )
        }
    )
    ref = f"e-0-{fact.fact_id}"
    evidence = {
        ref: dict(
            original_fact_id=fact.fact_id,
            subject_id="subject-0",
            evidence_id=ref,
            source_id=f"s-0-{source.source_id}",
            source_url=source.canonical_url,
            attribution=source.attribution,
            locator=fact.locator,
            model_allowed=True,
            web_allowed=True,
            pdf_allowed=True,
        )
    }
    row: Row = dict(unit_id="f-snapshot", support=[ref], contrary=[], draft="历史报价")
    label = reading_preflight.prepare(original, row, evidence, "zh-CN")
    assert "IsThereAnyDeal" in label["reader_visible_source_credit"]
    assert "reader_visible_source_credit" not in row
    assert reading_preflight.prepare(original, label, evidence, "zh-CN") == label
    for attr in (
        "subject_id",
        "evidence_id",
        "original_fact_id",
        "source_id",
        "source_url",
        "attribution",
        "locator",
        "model_allowed",
        "web_allowed",
        "pdf_allowed",
    ):
        assert not reading_preflight.price_credit(
            original, row, {ref: {**evidence[ref], attr: None}}, "en"
        )
    assert not reading_preflight.price_credit(
        original,
        dict(row, contrary=["other"]),
        {**evidence, "other": {"original_fact_id": second.fact_id}},
        "en",
    )


def _run(
    *, reject: bool = False, wrong_number: bool = False, change_script: bool = False
) -> tuple[Row, Row, list[tuple[int, str]]]:
    original = _original()
    spec = replace(
        cohort_manifest.OPENTTD,
        title="Reader proof",
        start=400,
        repair_language_finals=True,
        review_localized_findings=True,
        review_localized_quotes=True,
        preserve_synthesis=True,
    )
    rows: Row = {}
    texts: Row = {}
    evidence: Row = {
        "a": {"statement": "A new scale."},
        "b": {"statement": "Two personal accounts."},
        "c": {"statement": "A short climb."},
    }
    for key, section, ref in (
        ("summary", "executive_summary", "a"),
        ("body", "product_positioning", "a"),
        ("safe", "game_profile", "c"),
        ("f-comp", "competitor_comparison", "b"),
    ):
        rows[key] = dict(
            unit_id=key,
            section=section,
            classification="observation",
            source_credits={},
            support=[ref],
            contrary=[],
            draft={"text": "Two accounts.", "rationale": "A ranking."}
            if key == "f-comp"
            else evidence[ref]["statement"],
        )
        texts[key] = {lang: rows[key]["draft"] for lang in LOCALE}
        if ref == "a":
            texts[key]["zh-TW"] = (
                "前所未有的宏大规模。" if change_script else "前所未有的宏大規模。"
            )
        if ref == "b":
            texts[key]["zh-CN"] = {"text": "两份体验。", "rationale": "这两者相同。"}
    flow = cohort_trial.review_passages(
        spec,
        original,
        "a" * 64,
        rows,
        texts,
        {lang: {} for lang in LOCALE},
        evidence,
        {},
    )
    step = next(flow)
    sent = []
    while True:
        i = step.ordinal - 400
        sent.append((i, step.packet.fingerprint))
        assert step.packet.wire["max_output_tokens"] == spec.nodes[i].output_cap
        m = json.loads(step.packet.wire["input"])
        items = {r["unit_id"]: r for r in m["units"]}
        reply: Row = {"edition_sha256": m["edition_sha256"]}
        if i == 1:
            assert set(items) == {"f-comp"}
            reply["items"] = [
                dict(
                    unit_id="f-comp",
                    corrections=[
                        dict(location="zh-CN/rationale", wording="只是一组评论。")
                    ],
                )
            ]
        elif i in (8, 10):
            assert set(items) == ({"f-comp"} if i == 8 else {"body"})
            if i == 8:
                assert (
                    items["f-comp"]["current_reading"]["rationale"] == "只是一组评论。"
                )
                fields = [
                    dict(field="text", text="两份体验。"),
                    dict(field="rationale", text="两位玩家的说法不能代表整体。"),
                ]
            else:
                assert set(items["body"]["evidence"]) == {"a"}
                fields = [
                    dict(
                        field="text",
                        text="全新規模 99。\n" if wrong_number else "全新規模。\n",
                    )
                ]
            reply["changes"] = [dict(unit_id=next(iter(items)), fields=fields)]
        else:
            if i == 5 and change_script:
                assert items["body"]["script_hints"]["text"]
            if i == 9:
                assert set(items) == {"f-comp"}
            if i == 11:
                assert set(items) == {"summary", "body"}
                assert all(r["draft"] == "全新規模。" for r in items.values())
            decisions = {}
            for key, row in items.items():
                vote: Row = {
                    "verdict": "accept_supported",
                    "e": row["support"],
                    "x": "Supported.",
                }
                if i == 0 and key == "f-comp":
                    vote.update(
                        verdict="source_supported_revise_fields",
                        returned_fields=["zh-CN/rationale"],
                    )
                if (
                    (i == 4 and key == "f-comp")
                    or (i == 5 and key in {"body", "summary"})
                    or (i == 11 and reject)
                ):
                    vote.update(
                        verdict="revise_overstatement", x="Unsupported ranking."
                    )
                decisions[key] = vote
            reply["decisions"] = decisions
        try:
            step = flow.send(Answer(step.packet.fingerprint, f"resp_test_{i}", reply))
        except StopIteration as done:
            output, proof = done.value
            return output, proof, sent


@pytest.mark.parametrize(
    ("reject", "wrong_number"), [(False, False), (True, False), (False, True)]
)
def test_after_content_edit_reuse_accepted_siblings_only_recheck_changes(
    reject: bool, wrong_number: bool
) -> None:
    result, proof, sent = _run(
        reject=reject, wrong_number=wrong_number, change_script=True
    )
    assert [i for i, _ in sent] == [0, 1, 2, 3, 4, 5, 8, 9, 10] + (
        [] if wrong_number else [11]
    )
    assert len({h for _, h in sent}) == len(sent)
    assert "repair" not in proof["final"]["en"]
    tw = proof["final"]["zh-TW"]
    original = tw["repair"]["first_final"]
    assert original["decisions"]["body"]["action"] == "revise"
    assert original["decisions"]["safe"] == tw["decisions"]["safe"]
    assert "body" not in result["first_candidate"]["zh-TW"]
    assert "f-comp" not in result["first_candidate"]["zh-CN"]
    assert (
        result["candidate"]["zh-CN"]["f-comp"]["draft"]["rationale"]
        == "两位玩家的说法不能代表整体。"
    )
    assert tw["repair"]["revision_source"] == {"body": "body", "summary": "body"}
    if reject or wrong_number:
        assert (
            "body" not in result["candidate"]["zh-TW"]
            and tw["repair"]["accepted"] == []
        )
        assert tw["locations"]["body"]["reason"] == (
            "Unsupported ranking." if reject else "No valid corrected wording."
        )
    else:
        assert result["candidate"]["zh-TW"]["body"]["draft"] == "全新規模。"
        assert result["candidate"]["zh-TW"]["body"]["support"] == ["a"]
        assert tw["locations"]["summary"]["retained"] == "body"
        assert "summary" not in result["candidate"]["zh-TW"]
        assert (
            result["candidate"]["zh-TW"]["safe"]
            == result["first_candidate"]["zh-TW"]["safe"]
        )
        assert sent == _run(change_script=True)[2]


def _returned_comparisons() -> tuple[Row, Row, Row, Row]:
    entries = [
        (
            "speaker",
            "player_feedback_themes",
            "comment",
            "I used to dismiss the first game. Now it is king.",
            "The original is now the undisputed best.",
        ),
        (
            "contrast",
            "competitor_comparison",
            "profile",
            "Both games feature short hikes.",
            {
                "text": "These are the closest substitutes.",
                "limitations": "No sales data.",
            },
        ),
    ]
    units: Row = {}
    rows: Row = {}
    evidence: Row = {}
    final: Row = dict(decisions={}, locations={}, invalid={})
    for key, section, ref, source, draft in entries:
        units[key] = dict(
            unit_id=key,
            section=section,
            classification="quotation" if key == "speaker" else "observation",
            support=[ref],
            contrary=[],
            draft=source,
        )
        rows[key] = {**units[key], "draft": draft}
        evidence[ref] = {"statement": source}
        if key == "speaker":
            evidence[ref].update(stream="steam_reviews", kind="player_text")
            rows[key]["reader_visible_source_credit"] = "One Steam player · translated"
        final["locations"][key] = {"action": "exclude"}
        final["decisions"][key] = dict(
            action="revise",
            reason="overstatement",
            explanation="Remove unsupported consensus."
            if key == "speaker"
            else "Ranking not supported.",
            evidence_ids=[ref],
            duplicate_of=None,
        )
    return units, rows, evidence, final


@pytest.mark.parametrize("recheck_accepts", [False, True])
def test_repair_preserves_voice_and_uncertainty_without_reopening_sc116(
    recheck_accepts: bool,
) -> None:
    original = _original()
    node = replace(
        cohort_manifest.OPENTTD, start=400, repair_language_finals=True
    ).nodes[6]
    units, rows, evidence, final = _returned_comparisons()
    proof: Row = {"final": {"en": final}}
    editions: Row = {"candidate": {"en": {}}}

    def open_pair(*, replay: bool) -> Generator[Awaiting, Answer, None]:
        return cohort_trial.repair_language(
            "Reader proof",
            original,
            "en",
            node,
            units,
            rows,
            evidence,
            editions,
            proof,
            only=frozenset(rows),
            replay_sc116=replay,
        )

    replay = open_pair(replay=True)
    old = next(replay).packet
    replay.close()
    assert (
        old.fingerprint
        == "0149e7780129a26727a2414483d3f78e238d49a4bb9f96c1e95332832d0c48a6"
    )
    flow = open_pair(replay=False)
    edit = next(flow)
    assert edit.packet.wire["input"] == old.wire["input"]
    assert edit.packet.fingerprint != old.fingerprint
    instructions = edit.packet.wire["instructions"]
    assert "Preserve the force" in instructions
    assert "commercial substitution" in instructions
    text = "I once dismissed the original. Now it is king to me."
    contrast = "The two titles both feature short hikes."
    limit = "These descriptions do not establish whether one could replace the other."
    reply = dict(
        edition_sha256=json.loads(edit.packet.wire["input"])["edition_sha256"],
        changes=[
            dict(unit_id="speaker", fields=[dict(field="text", text=text)]),
            dict(
                unit_id="contrast",
                fields=[
                    dict(field="text", text=contrast),
                    dict(field="limitations", text=limit),
                ],
            ),
        ],
    )
    review = flow.send(Answer(edit.packet.fingerprint, "resp_test_rewrite", reply))
    assert (edit.ordinal, review.ordinal) == (406, 407)
    check = json.loads(review.packet.wire["input"])
    proposals = {r["unit_id"]: r for r in check["units"]}
    assert proposals["speaker"]["draft"] == text
    assert (
        proposals["speaker"]["reader_visible_source_credit"]
        == rows["speaker"]["reader_visible_source_credit"]
    )
    assert proposals["contrast"]["draft"] == {"text": contrast, "limitations": limit}
    assert all(r["previous_reading"] == rows[k]["draft"] for k, r in proposals.items())
    assert proposals["speaker"]["evidence"] == {"comment": evidence["comment"]}
    assert proposals["contrast"]["evidence"] == {"profile": evidence["profile"]}
    verdict = "accept_supported" if recheck_accepts else "revise_missing_qualification"
    decisions = {
        key: dict(verdict=verdict, e=row["support"], x="Independent review.")
        for key, row in proposals.items()
    }
    with pytest.raises(StopIteration):
        flow.send(
            Answer(
                review.packet.fingerprint,
                "resp_test_independent",
                dict(edition_sha256=check["edition_sha256"], decisions=decisions),
            )
        )
    assert editions["first_candidate"]["en"] == {}
    assert proof["final"]["en"]["repair"]["first_final"] == final
    visible = editions["candidate"]["en"]
    if recheck_accepts:
        assert visible["speaker"]["draft"] == text
        assert visible["contrast"]["draft"]["limitations"] == limit
        assert {k: r["support"] for k, r in visible.items()} == {
            "speaker": ["comment"],
            "contrast": ["profile"],
        }
    else:
        assert visible == {}
        assert all(
            place["action"] == "exclude"
            for place in proof["final"]["en"]["locations"].values()
        )


def test_earlier_reason_and_latest_update_keep_distinct_referents() -> None:
    units, rows, evidence, final = _returned_comparisons()
    key = "speaker"
    source = (
        "I kept playing older builds for lack of alternatives. This update is king."
    )
    units[key]["draft"] = evidence["comment"]["statement"] = source
    rows[key]["draft"] = "I kept playing. The new release is everyone's favourite."
    proof: Row = {"final": {"en": final}}
    editions: Row = {"candidate": {"en": {}}}
    node = replace(
        cohort_manifest.OPENTTD, start=400, repair_language_finals=True
    ).nodes[6]
    flow = cohort_trial.repair_language(
        "Version history",
        _original(),
        "en",
        node,
        units,
        rows,
        evidence,
        editions,
        proof,
        only=frozenset({key}),
    )
    edit = next(flow)
    prompt = edit.packet.wire["instructions"]
    assert "version and time" in prompt and "commercial substitution" not in prompt
    request = json.loads(edit.packet.wire["input"])
    assert [item["unit_id"] for item in request["units"]] == [key]
    assert request["units"][0]["evidence"]["comment"]["statement"] == source
    swapped = "I used to consider the earlier releases king. I now see no alternative."
    review = flow.send(
        Answer(
            edit.packet.fingerprint,
            "resp_test_swapped",
            dict(
                edition_sha256=request["edition_sha256"],
                changes=[dict(unit_id=key, fields=[dict(field="text", text=swapped)])],
            ),
        )
    )
    question = json.loads(review.packet.wire["input"])
    assert "which version each judgment concerns" in review.packet.wire["instructions"]
    assert question["units"][0]["draft"] == swapped
    assert question["units"][0]["evidence"]["comment"]["statement"] == source
    explanation = "Praise concerns the update. Earlier builds lacked alternatives."
    with pytest.raises(StopIteration):
        flow.send(
            Answer(
                review.packet.fingerprint,
                "resp_test_return",
                dict(
                    edition_sha256=question["edition_sha256"],
                    decisions={
                        key: dict(
                            verdict="revise_missing_qualification",
                            e=["comment"],
                            x=explanation,
                        )
                    },
                ),
            )
        )
    assert editions["candidate"]["en"] == {}
    result = proof["final"]["en"]
    assert result["locations"][key]["reason"] == explanation
    assert result["decisions"]["contrast"] == final["decisions"]["contrast"]
    assert result["repair"]["accepted"] == []


def test_no_implicit_recheck_or_unreviewed_publication() -> None:
    first, proof, _ = _run()
    final = proof["final"]["zh-TW"]
    audit = final["repair"]
    first_final = audit["first_final"]
    corrected = first["candidate"]["zh-TW"]["body"]
    before = {**corrected, "draft": "Previous text."}
    units = {"body": before}
    initial = {
        **first_final,
        "decisions": {"body": first_final["decisions"]["body"]},
        "locations": {"body": first_final["locations"]["body"]},
    }
    checked = audit["decisions"]["body"]

    def publish(proposal: Row, decision: Row) -> None:
        final_repair.merge(
            units,
            units,
            initial,
            {"body": proposal},
            {"body": decision},
            {},
            dict(requested=["body"], withdrawn=[]),
        )

    with pytest.raises(ValueError, match="identity"):
        publish({**corrected, "support": ["b"]}, checked)
    with pytest.raises(ValueError, match="evidence"):
        publish(corrected, {**checked, "evidence_ids": ["b"]})
    with pytest.raises(ValueError, match="identity"):
        publish(before, checked)
    with pytest.raises(ValueError, match="scope"):
        final_repair.merge(
            units,
            units,
            initial,
            {"body": corrected},
            {},
            {},
            dict(requested=["body"], withdrawn=[]),
        )
    with pytest.raises(ValueError, match="registered revision"):
        next(
            final_repair.revise(
                _original(),
                "test",
                "zh-TW",
                replace(
                    cohort_manifest.OPENTTD, start=500, repair_language_finals=True
                ).nodes[-2],
                units,
                units,
                {},
                final,
            )
        )
    removed = deepcopy(first["candidate"]["zh-TW"])
    removed.pop("body")
    with pytest.raises(ValueError, match="no matching retained"):
        passage_vote.check_duplicate_destinations(
            {"summary": before}, removed, final["locations"]
        )
    with pytest.raises(ValueError, match="eligible evidence"):
        next(
            final_repair.revise(
                _original(),
                "test",
                "zh-TW",
                replace(
                    cohort_manifest.OPENTTD, start=500, repair_language_finals=True
                ).nodes[-2],
                units,
                units,
                {"a": {"model_allowed": False}},
                initial,
            )
        )
