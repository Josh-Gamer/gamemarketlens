"""The shared review must see each published field before a finding can be revised."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
    edition_review,
    finding_revision,
    localized_quote_review,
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


@pytest.mark.parametrize("field_scoped", [False, True])
def test_one_rereview_checks_each_language_and_keeps_other_valid_decisions(
    field_scoped: bool,
) -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    sample = replace(
        cohort_manifest.OPENTTD,
        title="Offline transport study",
        preserve_synthesis=field_scoped,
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
            returned = accept | {"verdict": "revise_overstatement", "x": reason}
            if field_scoped:
                returned.update(
                    verdict=finding_revision.VERDICT,
                    returned_fields=[f"{lang}/rationale" for lang in LOCALE],
                )
            reply["decisions"] = {other: accept, finding: returned}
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


@pytest.mark.parametrize("recheck", ["accept_supported", "revise_overstatement"])
def test_return_one_rationale_preserves_other_languages_and_fields(
    recheck: str,
) -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    sample = replace(cohort_manifest.OPENTTD, review_localized_findings=True)
    key, ref = "f-origin", "source"
    fields = {
        "en": {"text": "One player's account.", "rationale": "The authority declined."},
        "zh-CN": {"text": "一位玩家的经历。", "rationale": "交通机构拒绝了。"},
        "zh-TW": {"text": "一位玩家的經歷。", "rationale": "村民拒絕了。"},
    }
    unit = dict(
        unit_id=key,
        section="player_feedback_themes",
        classification="interpretation",
        draft=fields["en"],
        support=[ref],
        contrary=[],
        source_credits={},
    )
    editions: Row = {}
    flow = cohort_trial.review_passages(
        sample,
        original,
        "a" * 64,
        {key: unit},
        {key: fields.copy()},
        {lang: {} for lang in LOCALE},
        {ref: {"statement": "The local authority declined."}},
        editions,
    )
    step = next(flow)
    accept = {
        "verdict": "accept_supported",
        "x": "Checked against the original.",
        "e": [ref],
    }
    returned = accept | {
        "verdict": finding_revision.VERDICT,
        "x": "Only the Traditional rationale misidentifies the actor.",
        "returned_fields": ["zh-TW/rationale"],
    }

    def answer(value: Row) -> Answer:
        return Answer(
            step.packet.fingerprint,
            "resp_fixture",
            {
                "edition_sha256": json.loads(step.packet.wire["input"])[
                    "edition_sha256"
                ],
                **value,
            },
        )

    for invalid in ("zh-TW/priority", "zh-TW/private", "unknown/text"):
        with pytest.raises(ValidationError):
            step.packet.validate(
                answer(
                    {"decisions": {key: returned | {"returned_fields": [invalid]}}}
                ).value
            )
    step = flow.send(answer({"decisions": {key: returned}}))
    assert step.ordinal == sample.start + 1
    (row,) = json.loads(step.packet.wire["input"])["units"]
    assert row["prior"] == {"zh-TW": fields["zh-TW"]}
    assert row["decision"]["returned_fields"] == ["zh-TW/rationale"]
    wording = "交通機構拒絕了。"
    step = flow.send(
        answer(
            {
                "items": [
                    {
                        "unit_id": key,
                        "corrections": [
                            {"location": "zh-TW/rationale", "wording": wording},
                            {
                                "location": "en/text",
                                "wording": "An unrequested English edit.",
                            },
                        ],
                    }
                ]
            }
        )
    )
    assert step.ordinal == sample.start + 2
    (row,) = json.loads(step.packet.wire["input"])["units"]
    updated = fields["zh-TW"] | {"rationale": wording}
    assert row["unit_id"] == f"{key}/zh-TW"
    assert row["returned_fields"] == ["zh-TW/rationale"]
    assert row["draft"] == updated and row["previous_reading"] == fields["zh-TW"]
    assert row["support"] == [ref]
    step = flow.send(
        answer({"decisions": {row["unit_id"]: accept | {"verdict": recheck}}})
    )
    expected = fields | {"zh-TW": updated}
    finals = []
    while True:
        lang = tuple(LOCALE)[step.ordinal - sample.start - 3]
        finals.append(lang)
        (row,) = json.loads(step.packet.wire["input"])["units"]
        assert row["unit_id"] == key and row["draft"] == expected[lang]
        try:
            step = flow.send(answer({"decisions": {key: accept}}))
        except StopIteration as done:
            editions, proof = done.value
            break
    assert finals == (
        list(LOCALE) if recheck == "accept_supported" else ["en", "zh-CN"]
    )
    assert "en" in proof["revision_errors"][key]
    for lang in LOCALE:
        body = editions["candidate"][lang]
        if lang == "zh-TW" and recheck != "accept_supported":
            assert key not in body
        else:
            assert body[key]["draft"] == expected[lang] and body[key]["support"] == [
                ref
            ]


@pytest.mark.parametrize("wrong_shape", [False, True])
def test_quote_and_finding_share_one_revision_without_crossing_scopes(
    wrong_shape: bool,
) -> None:
    finding = {lang: {"rationale": "Original reason."} for lang in LOCALE}
    quote = {"en": "Original", "zh-CN": "原译", "zh-TW": "原譯"}
    request = {
        "units": [{"unit_id": "q"}, {"unit_id": "f"}],
        "edition_sha256": "a" * 64,
    }
    corrections: Row = {
        "corrections": [{"location": "en/rationale", "wording": "Revised."}]
    }
    translations = {"corrected": {"en": None, "zh-CN": None, "zh-TW": "修正譯文"}}
    revised, errors = localized_quote_review.edited_readings(
        {
            "edition_sha256": request["edition_sha256"],
            "items": [
                {"unit_id": "q", **translations},
                {"unit_id": "f", **(translations if wrong_shape else corrections)},
            ],
        },
        request,
        {"q": quote, "f": finding},
        {"q": ["zh-TW"], "f": ["en"]},
        {"f": ["en/rationale"]},
    )
    assert revised["q"] == quote | {"zh-TW": "修正譯文"}
    if wrong_shape:
        assert revised["f"] == finding and set(errors["f"]) == {"en"}
    else:
        assert revised["f"] == finding | {"en": {"rationale": "Revised."}}
        assert not errors


@pytest.mark.parametrize(
    ("fields", "languages", "current", "valid"),
    [
        (["rationale"], tuple(LOCALE), True, True),
        (["rationale"], ("en",), True, False),
        (["text"], tuple(LOCALE), True, False),
        (["rationale", "rationale"], tuple(LOCALE), True, False),
        (["rationale"], tuple(LOCALE), False, False),
    ],
)
def test_grouped_edits_match_exact_language_field_scope(
    fields: list[str], languages: tuple[str, ...], current: bool, valid: bool
) -> None:
    key = "f-comparison"
    old = {lang: {"text": "Claim", "rationale": "Old"} for lang in LOCALE}
    wording = {lang: f"Revised {lang}" for lang in LOCALE}
    request = {"units": [{"unit_id": key}], "edition_sha256": "a" * 64}
    revised, errors = localized_quote_review.edited_readings(
        {
            "edition_sha256": request["edition_sha256"],
            "items": [
                {
                    "unit_id": key,
                    "edits": [
                        {"field": field, "readings": wording} for field in fields
                    ],
                }
            ],
        },
        request,
        {key: old},
        {key: list(languages)},
        {key: [f"{lang}/rationale" for lang in languages]},
        allow_grouped_finding_edits=current,
    )
    if valid:
        assert not errors
        assert revised[key] == {
            lang: old[lang] | {"rationale": wording[lang]} for lang in LOCALE
        }
    else:
        assert revised[key] == old and set(errors[key]) == set(languages)


def test_only_a_retained_paragraph_can_replace_a_scoped_synthesis() -> None:
    words = {
        "text": "Two players describe the same feature differently.",
        "rationale": "One enjoyed planning. Another found later management tedious.",
        "limitations": "Only these accounts were compared.",
    }
    comparison = dict(
        section="player_feedback_themes",
        draft=words,
        classification="interpretation",
        support=["positive", "negative"],
        contrary=[],
    )
    units = {
        "first": {**comparison, "draft": "Planning was fun.", "support": ["positive"]},
        "second": {**comparison, "draft": "Later tedium.", "support": ["negative"]},
        "unqualified": {**comparison, "draft": {**words, "limitations": ""}},
        "different_reason": {**comparison, "draft": {**words, "rationale": "Mixed."}},
        "summary": {**comparison, "section": "executive_summary"},
        "comparison": comparison,
    }
    votes = {
        key: {"action": "accept", "reason": "supported", "evidence_ids": row["support"]}
        for key, row in units.items()
    }
    final = edition_review.final_locations(units, units, votes, {})
    assert set(final["published"]) == set(units) - {"summary"}
    assert final["locations"]["summary"] == {
        "action": "duplicate",
        "retained": "comparison",
        "section": comparison["section"],
    }
    del votes["comparison"]
    returned = edition_review.final_locations(
        units, units, votes, {"comparison": "Source attribution needs correction."}
    )
    assert returned["published"]["summary"]["draft"] == words
    assert returned["published"]["summary"]["support"] == ["positive", "negative"]


def test_finding_patch_requires_each_returned_wording_once() -> None:
    old = {
        "zh-CN": {"text": "旧", "rationale": "旧依据"},
        "zh-TW": {"rationale": "舊依據"},
    }
    places = ["zh-CN/text", "zh-CN/rationale", "zh-TW/rationale"]
    change = {"location": "zh-CN/text", "wording": "新"}
    for submitted in ([], [change, change], [change], [change | {"wording": "旧"}]):
        update = finding_revision.FindingEdit.model_validate(
            {
                "unit_id": "f",
                "corrections": [
                    *submitted,
                    {"location": "zh-TW/rationale", "wording": "新依據"},
                ],
            }
        )
        reviewed, errors = finding_revision.corrected_readings(old, places, update)
        assert set(errors) == {"zh-CN"}
        assert reviewed["zh-CN"] == old["zh-CN"] and reviewed["zh-TW"] == {
            "rationale": "新依據"
        }
