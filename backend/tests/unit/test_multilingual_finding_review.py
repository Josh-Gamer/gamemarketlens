"""The shared review must see each published field before a finding can be revised."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.editions import (
    LOCALE,
    finding_readings,
)


def test_review_only_printed_finding_fields() -> None:
    fields = {"text": "An individual example.", "rationale": "The player reported it."}
    row = {"draft": fields}
    translations: Row = {"en": fields, "zh-CN": None, "zh-TW": fields}
    assert finding_readings(row, translations) == {"en": fields, "zh-TW": fields}
    for wrong in (
        "A different record",
        {"text": "Missing field"},
        fields | {"private": "x"},
    ):
        with pytest.raises(ValueError, match="original fields"):
            finding_readings(row, translations | {"en": wrong})


def test_one_rereview_checks_each_language_and_keeps_other_valid_decisions() -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    sample = replace(
        cohort_manifest.OPENTTD,
        title="Offline transport study",
        review_localized_findings=True,
        review_localized_quotes=True,
    )
    finding = "f-feedback"
    other = "f-different-observation"
    texts = {
        "en": ("One player's example.", "Residents wanted a station.", "One account."),
        "zh-CN": ("一位玩家的例子。", "居民想建车站。", "一条评论。"),
        "zh-TW": ("一位玩家的例子。", "居民想建車站。", "一則評論。"),
    }
    revised = {
        "en": "The transport authority initially declined.",
        "zh-CN": "交通管理机构起初没有同意。",
        "zh-TW": "居民改變了想法。",
    }
    old = {
        lang: dict(zip(("text", "rationale", "limitations"), values, strict=True))
        for lang, values in texts.items()
    }
    readings: Row = {
        finding: old,
        other: {lang: {"text": "Another observation."} for lang in LOCALE},
    }
    ref = "e-test"
    units = {
        key: dict(
            unit_id=key,
            draft=words["en"],
            classification="interpretation",
            section="player_feedback_themes",
            support=[ref],
            contrary=[],
            source_credits={},
        )
        for key, words in readings.items()
    }
    evidence = {ref: {"statement": "The transport authority initially declined."}}
    editions: Row = {}
    flow = cohort_trial.review_passages(
        sample,
        original,
        "a" * 64,
        units,
        readings,
        {lang: {} for lang in LOCALE},
        evidence,
        editions,
    )
    step = next(flow)
    visited = []
    while True:
        offset = step.ordinal - sample.start
        visited.append(offset)
        material = json.loads(step.packet.wire["input"])
        rows = {r["unit_id"]: r for r in material["units"]}
        reply: Row = {"edition_sha256": material["edition_sha256"]}
        accept = {"verdict": "accept_supported", "e": [ref], "x": "Scope verified."}
        reason = "The source does not identify the residents as the speaker."
        if offset == 0:
            assert rows[finding]["finding_readings"] == old
            assert rows[finding]["evidence"] == evidence
            reply["decisions"] = {
                other: accept,
                finding: accept | {"verdict": "revise_overstatement", "x": reason},
            }
        elif offset == 1:
            assert set(rows) == {finding}
            reply["items"] = [
                {
                    "unit_id": finding,
                    "edits": [{"field": "rationale", "readings": revised}],
                }
            ]
        elif offset == 2:
            assert set(rows) == {f"{finding}/{lang}" for lang in LOCALE}
            votes = {}
            for key, row in rows.items():
                lang = row["language"]
                assert row["draft"] == old[lang] | {"rationale": revised[lang]}
                assert row["previous_reading"] == old[lang]
                assert row["requested_correction"] == reason
                assert row["evidence"] == evidence
                votes[key] = (
                    accept | {"verdict": "revise_overstatement", "x": reason}
                    if lang == "zh-TW"
                    else accept
                )
            reply["decisions"] = votes
        else:
            lang = tuple(LOCALE)[offset - 3]
            assert set(rows) == ({other} if lang == "zh-TW" else {finding, other})
            if finding in rows:
                assert rows[finding]["draft"] == old[lang] | {
                    "rationale": revised[lang]
                }
            reply["decisions"] = {key: accept for key in rows}
        try:
            step = flow.send(
                Answer(step.packet.fingerprint, f"resp_test_{offset}", reply)
            )
        except StopIteration as done:
            published, proof = done.value
            break
    assert visited == [0, 1, 2, 3, 4, 5]
    for lang in LOCALE:
        body = published["candidate"][lang]
        assert other in body
        if lang == "zh-TW":
            assert finding not in body
            assert proof["final"][lang]["locations"][finding]["reason"] == reason
        else:
            assert body[finding]["draft"] == old[lang] | {"rationale": revised[lang]}
            assert body[finding]["support"] == [ref]
