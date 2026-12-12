"""A shared source inventory must survive first finals, placement and repair."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from game_market_intel.publication.reader import offer_owner, offer_text
from game_market_intel.publication.study_reading import as_publication, project_reading
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    cohort_trial,
    reading_coverage,
)
from game_market_intel.research_reports.quality_pair.cohort_manifest import Sample
from game_market_intel.research_reports.quality_pair.content import (
    Row,
    claim_unit,
    edition,
    source_record,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.editions import LOCALE

KEPT = {"meaning": "kept", "scope": "kept", "figures": "kept"}


def test_saved_store_identity_survives_both_arms_and_publication() -> None:
    raw = (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    original = JointReportExport.model_validate_json(raw)
    report = original.report
    assert original.pricing
    sources = {s.source_id: s for s in report.source_records}
    facts = {f.fact_id: f for f in report.structured_facts if f.stream == "itad"}
    bank = {k: source_record(f, sources[f.source_id]) for k, f in facts.items()}
    claims = [c for c in report.report_claims if c.fact_ids[0] in bank]
    seed = [
        {**claim_unit(c), "evidence": {c.fact_ids[0]: bank[c.fact_ids[0]]}}
        for c in claims
    ]
    assert len(claims) == 4
    spec = Sample("Test", "1" * 64, "2" * 64, 400, 399, (), "3" * 64, len(seed))
    baseline: Row = {}
    for lang in LOCALE:
        texts = {}
        for c in claims:
            offer = offer_owner(original, facts[c.fact_ids[0]])
            assert offer is not None
            texts[c.claim_id] = offer_text(offer, language=lang)
        baseline[lang] = edition(
            language=lang,
            units=[
                dict(
                    unit_id=c.claim_id,
                    reading=texts[c.claim_id],
                    fact_ids=list(c.fact_ids),
                )
                for c in claims
            ],
        )
    units, readings, credits, evidence = cohort_trial.common_material(
        spec, original, {"subject": "Test", "units": seed}, baseline
    )
    flow = cohort_trial.review_passages(
        spec,
        original,
        "a" * 64,
        units,
        readings,
        credits,
        evidence,
        {"baseline": baseline},
    )
    step = next(flow)
    while True:
        data = json.loads(step.packet.wire["input"])
        votes = {}
        for row in data["units"]:
            vote: Row = dict(verdict="accept_supported", e=row["support"], x="Matched.")
            if step.ordinal != 400:
                vote["c"] = KEPT
            votes[row["unit_id"]] = vote
        answer = dict(edition_sha256=data["edition_sha256"], decisions=votes)
        try:
            step = flow.send(Answer(step.packet.fingerprint, "resp_test", answer))
        except StopIteration as done:
            output, proof = done.value
            break
    for lang in LOCALE:
        for arm in ("baseline", "candidate"):
            result = project_reading(
                original, "a" * 64, arm, lang, output, proof, units, evidence
            )
            paragraphs = [p for s in result.sections for p in s.paragraphs]
            assert len(paragraphs) == (4 if arm == "baseline" else 2)
            document = as_publication(raw, original, result, report.generated_at)
            for p in paragraphs:
                ref = p.supporting[0]
                shop = original.pricing.offers[
                    int(facts[ref].locator.split("/")[-1])
                ].shop
                assert p.credit.endswith(f"{shop.name} · US")
                assert any(
                    b.label == p.credit and b.text == p.text and b.references == (ref,)
                    for chapter in document.sections
                    for b in chapter.blocks
                )
    corrupted = deepcopy(evidence)
    corrupted[next(iter(bank))]["statement"] = "a different price"
    with pytest.raises(ValueError, match="checklist"):
        project_reading(
            original, "a" * 64, "candidate", "en", output, proof, units, corrupted
        )


def _trial(*, fail_recheck: bool = False) -> tuple[Row, Row]:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    spec = Sample("Test", "1" * 64, "2" * 64, 400, 399, (), "3" * 64, 4)
    evidence: Row = {
        "player": {"statement": "I needed a guide to continue."},
        "other": {"statement": "There were no instructions."},
        "offer": {"statement": "An expired offer from Store A."},
    }
    units: Row = {}
    for key, section, support, contrary, draft in (
        (
            "copy",
            "executive_summary",
            ["player"],
            [],
            "One player needed a guide to continue.",
        ),
        (
            "body",
            "player_feedback_themes",
            ["player"],
            [],
            "One player needed a guide to continue.",
        ),
        (
            "contrast",
            "competitor_comparison",
            ["other"],
            ["player"],
            "The reports differ. Neither shows a general trend.",
        ),
        ("price", "pricing", ["offer"], [], "A past offer from Store A."),
    ):
        units[key] = dict(
            unit_id=key,
            section=section,
            classification="observation",
            source_credits={},
            support=support,
            contrary=contrary,
            draft=draft,
        )
    readings: Row = {k: {lang: u["draft"] for lang in LOCALE} for k, u in units.items()}
    readings["copy"]["zh-TW"] = readings["body"]["zh-TW"] = "有玩家看過攻略。"
    readings["contrast"]["zh-CN"] = "说法不同。"
    flow = cohort_trial.review_passages(
        spec,
        original,
        "a" * 64,
        units,
        readings,
        {lang: {} for lang in LOCALE},
        evidence,
        {},
    )
    step = next(flow)
    seen = []
    while True:
        index = step.ordinal - 400
        seen.append(index)
        data = json.loads(step.packet.wire["input"])
        items = {u["unit_id"]: u for u in data["units"]}
        reply: Row = {"edition_sha256": data["edition_sha256"]}
        if index in {8, 10}:
            key, text = (
                ("contrast", "说法不同，不能推断普遍趋势。")
                if index == 8
                else ("body", "一位玩家要靠攻略才能繼續玩。")
            )
            assert set(items) == {key}
            assert items[key]["original_claim"] == units[key]["draft"]
            reply["changes"] = [
                dict(unit_id=key, fields=[dict(field="text", text=text)])
            ]
        else:
            votes = {}
            for key, row in items.items():
                vote: Row = dict(
                    verdict="accept_supported",
                    e=row["support"] + row["contrary"],
                    x="Supported.",
                )
                if index:
                    assert row["source_reading"] == units[key]["draft"]
                    vote["c"] = KEPT.copy()
                if index == 4 and key == "contrast":
                    vote["c"]["scope"] = "missing"
                    vote["x"] = "No limitation on extrapolating."
                if (index == 5 or (fail_recheck and index == 11)) and key in (
                    "body",
                    "copy",
                ):
                    vote["c"]["meaning"] = "missing"
                    vote["x"] = "Loses dependence on the guide."
                votes[key] = vote
            reply["decisions"] = votes
        try:
            step = flow.send(
                Answer(step.packet.fingerprint, f"resp_test_{index}", reply)
            )
        except StopIteration as done:
            assert seen == [0, 3, 4, 5, 8, 9, 10, 11]
            output, proof = done.value
            return output, proof


@pytest.mark.parametrize("reject", [True, False])
def test_one_repair_per_language_with_independent_semantic_recheck(
    reject: bool,
) -> None:
    output, proof = _trial(fail_recheck=reject)
    assert len(proof["checklist"]) == 4
    assert proof["checklist"]["contrast"]["contrary"] == ["player"]
    assert "needed a guide" not in json.dumps(proof["checklist"])
    assert set(output["first_candidate"]) == {"zh-CN", "zh-TW"}
    for lang in LOCALE:
        final = proof["final"][lang]
        published = output["candidate"][lang]
        assert final["coverage"].keys() == proof["checklist"].keys()
        assert "source_reading" not in published["price"]
        assert "price" in published
        if lang == "zh-TW":
            first = final["repair"]["first_final"]
            assert first["coverage"]["body"]["action"] == "exclude"
            assert first["decisions"]["body"]["coverage"]["meaning"] == "missing"
            assert set(final["repair"]["requested"]) == {"body", "copy"}
            if reject:
                assert "body" not in published and "copy" not in published
                for key in ("body", "copy"):
                    assert (
                        final["coverage"][key]["reason"]
                        == "Loses dependence on the guide."
                    )
                continue
            assert "要靠攻略才能繼續玩" in published["body"]["draft"]
        if lang == "zh-CN":
            assert "不能推断" in published["contrast"]["draft"]
            assert final["repair"]["accepted"] == ["contrast"]
        assert "copy" not in published
        assert final["coverage"]["copy"]["paragraph"] == "body"
        assert final["coverage"]["copy"]["section"] == "player_feedback_themes"
        assert published["body"]["support"] == ["player"]


def test_reconcile_actual_paragraph_and_original_not_just_its_reference() -> None:
    output, proof = _trial()
    plan = proof["checklist"]
    published = output["candidate"]["en"]
    final = proof["final"]["en"]
    for changes in (
        dict(draft="Someone looked at a guide."),
        dict(section="pricing"),
        dict(reader_visible_source_credit="A different speaker"),
        dict(support=[], contrary=["player"]),
    ):
        altered = deepcopy(published)
        altered["body"].update(changes)
        with pytest.raises(ValueError):
            reading_coverage.reconcile(plan, altered, final)
    for change in ("claim", "target", "scope", "reason"):
        proof2, plan2 = deepcopy(final), deepcopy(plan)
        if change == "claim":
            plan2["copy"]["claim_sha256"] = "f" * 64
        if change == "target":
            proof2["locations"]["copy"]["retained"] = "copy"
        if change == "scope":
            proof2["decisions"]["body"]["coverage"]["scope"] = "missing"
        if change == "reason":
            proof2["locations"]["copy"] = dict(action="exclude", reason=" ")
        with pytest.raises(ValueError):
            reading_coverage.reconcile(plan2, published, proof2)


def test_no_promotion_of_unsupported_claims_and_no_missing_grades() -> None:
    with pytest.raises(ValidationError):
        reading_coverage.Coverage.model_validate({"meaning": "kept", "figures": "kept"})
    for state, expected in (
        ("changed", "revise"),
        ("narrowed", "accept"),
        ("unsupported", "omit"),
    ):
        vote: Row = {"action": "accept", "reason": "supported"}
        reading_coverage.assess(vote, {**KEPT, "figures": state})
        assert vote["action"] == expected
    blocked: Row = {"action": "omit", "reason": "wrong_subject"}
    reading_coverage.assess(blocked, {**KEPT, "scope": "missing"})
    assert blocked["action"] == "omit"
