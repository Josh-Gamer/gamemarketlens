"""Reader attribution and decision coverage for independent passage reviews."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
    localized_quote_review,
    passage_vote,
    valley_quote_trial,
    valley_review_manifest,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review_packet
from game_market_intel.research_reports.quality_pair.followup_review import (
    partition_checked_votes,
)
from game_market_intel.research_reports.quality_pair.saved_game_credit import (
    can_review_feedback_placement,
    credit,
    critic_review_evidence,
    review_credits,
    revisable_steam_quote,
)
from game_market_intel.research_reports.quality_pair.workflow import Awaiting


@pytest.fixture
def steam_quote() -> tuple[JointReportExport, Row, Row]:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    fact = next(
        f
        for f in original.report.structured_facts
        if f.stream == "steam_reviews" and f.model_eligible
    )
    claim = next(
        c
        for c in original.report.report_claims
        if c.classification == "quotation" and c.fact_ids == (fact.fact_id,)
    )
    unit = dict(
        unit_id=claim.claim_id,
        draft=claim.statement,
        classification=claim.classification,
        section=claim.section_id,
        support=list(claim.fact_ids),
        contrary=[],
    )
    source = next(
        s for s in original.report.source_records if s.source_id == fact.source_id
    )
    record = fact.model_dump(
        mode="json",
        exclude={"fact_id", "model_eligible"},
    )
    record.update(
        url=source.canonical_url,
        attribution=source.attribution,
        retrieved_at=source.model_dump(mode="json")["retrieved_at"],
    )
    return original, unit, {fact.fact_id: record}


def test_unsupported_rewrite_requires_the_original_quote_and_exact_vote(
    steam_quote: tuple[JointReportExport, Row, Row],
) -> None:
    original, unit, evidence = steam_quote
    (ref,) = unit["support"]
    vote = dict(action="revise", reason="unsupported", evidence_ids=[ref])
    assert revisable_steam_quote(original, unit, vote, evidence)
    for change in ({"action": "omit"}, {"evidence_ids": ["another-reference"]}):
        assert not revisable_steam_quote(original, unit, vote | change, evidence)
    for change in (
        {"classification": "analysis_inference"},
        {"unit_id": "claim-other"},
        {"draft": "Another player's opinion."},
        {"contrary": [ref]},
    ):
        assert not revisable_steam_quote(original, unit | change, vote, evidence)
    for field, changed_text in (
        ("kind", "store_text"),
        ("source_id", "other-source"),
        ("statement", "Different wording."),
        ("locator", "/another/comment"),
    ):
        altered = {ref: {**evidence[ref], field: changed_text}}
        assert not revisable_steam_quote(original, unit, vote, altered)
    facts = tuple(
        f.model_copy(update={"model_eligible": False}) if f.fact_id == ref else f
        for f in original.report.structured_facts
    )
    restricted = original.report.model_copy(update={"structured_facts": facts})
    ineligible = original.model_copy(update={"report": restricted})
    assert not revisable_steam_quote(ineligible, unit, vote, evidence)


@pytest.mark.parametrize(
    ("rereview", "traditional", "english_final"),
    [
        ("accept_supported", True, True),
        ("omit_unsupported", True, False),
        ("accept_supported", False, False),
        ("revise_missing_qualification", False, False),
        ("mixed_language_decisions", True, True),
        ("missing_tw", True, True),
        ("missing_correction", True, False),
    ],
)
def test_locale_only_rewrite_preserves_other_readers(
    steam_quote: tuple[JointReportExport, Row, Row],
    rereview: str,
    traditional: bool,
    english_final: bool,
) -> None:
    original, unit, evidence = steam_quote
    key = unit["unit_id"]
    (ref,) = unit["support"]
    sample = replace(
        cohort_manifest.VALLEY,
        shared=(),
        title="Steam fixture",
        unit_count=1,
        review_localized_quotes=True,
        compare_quote_text=True,
    )
    seed = edition(subject=sample.title, units=[unit], evidence=evidence)
    packet, _ = review_packet(seed, {key: []}, "Shared input")
    readings = {
        "en": "Every player's tactical choices are clear.",
        "zh-CN": "一位玩家觉得战术选择和成长过程很清晰。",
        "zh-TW": "一位玩家覺得戰術選擇和成長過程很清晰。" if traditional else None,
    }
    repair = "One player described clear tactical choices and progression."
    mixed = rereview in ("mixed_language_decisions", "missing_tw")
    if mixed:
        readings["zh-TW"] = "所有玩家皆認為戰術選擇十分清晰。"
    affected = ["en", "zh-TW"] if mixed else ["en"]
    extra_edit = rereview == "accept_supported" and traditional
    correction = {
        "en": None if rereview == "missing_correction" else repair,
        "zh-CN": "An unauthorized change to the Chinese edition."
        if extra_edit
        else None,
        "zh-TW": "一位玩家認為戰術選擇格外簡單。"
        if rereview == "mixed_language_decisions"
        else None,
    }
    submitted = [lang for lang in affected if correction[lang] is not None]
    editions: Row = {
        "baseline": {
            lang: edition(
                language=lang,
                units=[
                    dict(
                        unit_id=key,
                        original=unit["draft"],
                        reading=text,
                        fact_ids=[ref],
                    )
                ],
            )
            for lang, text in readings.items()
        }
    }

    def shared() -> cohort_trial.Flow:
        yield Awaiting(sample.previous_review, packet)
        raise AssertionError("The shared provider call must never run again.")

    flow = cohort_trial.run(sample, shared(), [], original, editions)
    step = next(flow)
    final_languages = []
    ordinals = []
    while True:
        offset = step.ordinal - sample.start
        ordinals.append(offset)
        material = json.loads(step.packet.wire["input"])
        row = material["units"][0]
        reply: Row = dict(edition_sha256=material["edition_sha256"])
        vote: Row = {"e": [ref], "x": "Checked this player's statement."}
        if offset == 0:
            assert row["reader_wordings"] == {
                lang: text for lang, text in readings.items() if text is not None
            }
            assert row["source_credits"] == {
                lang: editions["baseline"][lang]["units"][0][
                    "reader_visible_source_credit"
                ]
                for lang in readings
            }
            assert row["evidence"] == evidence
            assert row["draft"] == unit["draft"] == evidence[ref]["statement"]
            vote.update(
                verdict="source_supported_revise_readings", returned_languages=affected
            )
            if not traditional:
                bad = {**vote, "returned_languages": ["zh-TW"]}
                with pytest.raises(ValidationError):
                    step.packet.validate({**reply, "decisions": {key: bad}})
        elif offset == 1:
            assert row["decision"]["returned_languages"] == affected
            assert "literal_comparison" not in row
            assert material["evidence"] == evidence
            reply["items"] = [dict(unit_id=key, corrected=correction)]
        elif offset == 2:
            votes = {}
            for revised in material["units"]:
                lang = revised["language"]
                assert revised["original_unit_id"] == key
                assert revised["draft"] == correction[lang]
                assert ("literal_comparison" in revised) == (lang == "en")
                assert revised["evidence"] == evidence
                verdict = (
                    {"en": "accept_supported", "zh-TW": "revise_overstatement"}[lang]
                    if mixed
                    else rereview
                )
                votes[revised["unit_id"]] = {**vote, "verdict": verdict}
            assert set(votes) == {f"{key}/{lang}" for lang in submitted}
            reply["decisions"] = votes
        else:
            language = tuple(readings)[offset - 3]
            final_languages.append(language)
            assert ("literal_comparison" in row) == (language == "en")
            assert row["draft"] == (repair if language == "en" else readings[language])
            assert row["evidence"] == evidence
            vote["verdict"] = (
                "revise_overstatement"
                if language == "en" and not english_final
                else "accept_supported"
            )
        if offset not in (1, 2):
            reply["decisions"] = {key: vote}
        try:
            step = flow.send(
                Answer(step.packet.fingerprint, f"resp_test_{offset}", reply)
            )
        except StopIteration as finished:
            _, proof = finished.value
            break
    assert ordinals[:2] == [0, 1] and len(ordinals) == len(set(ordinals))
    assert (2 in ordinals) == bool(submitted)
    if extra_edit:
        assert "outside" in proof["revision_errors"][key]["zh-CN"]
    for lang in set(affected) - set(submitted):
        assert "No corrected wording" in proof["revision_errors"][key][lang]
    assert ("en" in final_languages) == (rereview == "accept_supported" or mixed)
    assert "zh-CN" in final_languages
    assert ("zh-TW" in final_languages) == (traditional and not mixed)
    assert proof["first_review"]["decisions"][key]["returned_languages"] == affected
    for lang in readings:
        body = editions["candidate"][lang]
        kept = {"en": english_final, "zh-CN": True, "zh-TW": traditional and not mixed}[
            lang
        ]
        assert (key in body) == kept
        if kept:
            assert body[key]["draft"] == (repair if lang == "en" else readings[lang])
            assert body[key]["support"] == [ref]


@pytest.mark.parametrize(
    ("independent", "final", "expected"),
    [
        ("accept_both", "accept_standalone", "short"),
        ("accept_both", "accept_both", "full"),
        ("accept_both", "omit_unsupported", None),
        ("accept_standalone", "accept_supported", "short"),
        ("accept_supported", "accept_supported", "full"),
        ("omit_unsupported", None, None),
    ],
)
@pytest.mark.parametrize("lang", ["en", "zh-CN", "zh-TW"])
def test_standalone_wording_must_pass_both_reviews(
    steam_quote: tuple[JointReportExport, Row, Row],
    independent: str,
    final: str | None,
    expected: str | None,
    lang: str,
) -> None:
    original, unit, evidence = steam_quote
    key = unit["unit_id"]
    refs = unit["support"]
    sample = replace(cohort_manifest.VALLEY, review_localized_quotes=True)
    short = {
        "en": "One player found the tactical choices clear.",
        "zh-CN": "一位玩家觉得战术选择很清晰。",
        "zh-TW": "一位玩家覺得戰術選擇很清晰。",
    }
    detail = {
        "en": "Every player shares that impression.",
        "zh-CN": "所有玩家都有这种感受。",
        "zh-TW": "所有玩家都有這種感受。",
    }
    full = f"{short[lang]}\n\n{detail[lang]}"
    original_readings = dict(short)
    original_readings[lang] = "Overbroad original wording."
    unit = {**unit, "source_credits": dict.fromkeys(short, "Steam")}
    flow = cohort_trial.review_passages(
        sample,
        original,
        "a" * 64,
        {key: unit},
        {key: dict(original_readings)},
        {language: {key: "Steam"} for language in short},
        evidence,
        {},
        corrected_only=True,
    )
    step = next(flow)
    offsets = []
    while True:
        offset = step.ordinal - sample.start
        offsets.append(offset)
        material = json.loads(step.packet.wire["input"])
        (row,) = material["units"]
        reply: Row = {"edition_sha256": material["edition_sha256"]}
        vote: Row = {"e": refs, "x": "Simulated independent decision."}
        if offset == 1:
            correction = dict.fromkeys(short, None) | {lang: full}
            reply["items"] = [{"unit_id": key, "corrected": correction}]
        else:
            assert row["evidence"] == evidence
            if offset == 0:
                vote.update(
                    verdict="source_supported_revise_readings",
                    returned_languages=[lang],
                )
            else:
                offered = offset == 2 or independent == "accept_both"
                assert ("standalone_reading" in row) == offered
                if offered:
                    assert row["standalone_reading"] == short[lang]
                else:
                    unoffered = vote | {"verdict": "accept_standalone"}
                    with pytest.raises(ValidationError):
                        step.packet.validate(reply | {"decisions": {key: unoffered}})
                already_short = offset != 2 and independent == "accept_standalone"
                assert row["draft"] == (short[lang] if already_short else full)
                vote["verdict"] = independent if offset == 2 else final
                wrong_source = {row["unit_id"]: vote | {"e": ["wrong-review"]}}
                with pytest.raises(ValidationError):
                    step.packet.validate(reply | {"decisions": wrong_source})
            reply["decisions"] = {row["unit_id"]: vote}
        try:
            step = flow.send(Answer(step.packet.fingerprint, f"resp_{offset}", reply))
        except StopIteration as done:
            editions, proof = done.value
            break
    expected_finals = [] if final is None else [3 + list(short).index(lang)]
    assert offsets == [0, 1, 2] + expected_finals
    final_vote = proof["final"][lang]["decisions"].get(key, {})
    if final == "accept_standalone":
        assert final_vote["wording_verdict"] == final
    for language, body in editions["candidate"].items():
        if language == lang and expected is None:
            assert key not in body
            continue
        wanted = full if language == lang and expected == "full" else short[language]
        assert list(body) == [key] and body[key]["draft"] == wanted
        assert body[key]["support"] == refs and body[key]["section"] == unit["section"]
        assert "Steam" in body[key]["reader_visible_source_credit"]
        assert "standalone_reading" not in body[key]


def test_localized_ballot_binds_present_readings_to_original_evidence(
    steam_quote: tuple[JointReportExport, Row, Row],
) -> None:
    original, unit, evidence = steam_quote
    key = unit["unit_id"]
    ref = unit["support"][0]
    words = {key: {"en": "A reader wording", "zh-CN": None}}
    for wrong in (
        {ref: {**evidence[ref], "source_id": "other-source"}},
        {ref: {**evidence[ref], "statement": "Another review."}},
        {ref: {**evidence[ref], "stream": "opencritic"}},
        {ref: {**evidence[ref], "url": "https://invalid.example/other-review"}},
    ):
        with pytest.raises(ValueError, match="Steam"):
            localized_quote_review.first_passages(original, {key: unit}, words, wrong)
    missing = {key: {"en": None, "zh-CN": None, "zh-TW": None}}
    (row,) = localized_quote_review.first_passages(
        original, {key: unit}, missing, evidence
    )
    assert "reader_wordings" not in row
    frozen = (*cohort_manifest.SAMPLES, valley_review_manifest.SAMPLE)
    assert all(not s.review_localized_quotes for s in frozen)
    assert not valley_quote_trial.SAMPLE.review_standalone_feedback


def test_standalone_choice_is_bound_to_the_submitted_paragraph_and_item() -> None:
    draft = " A player\r\nreported lag.\r\n\r\nOptional detail."
    shorter = " A player\r\nreported lag."
    extract = localized_quote_review.standalone_reading
    assert extract(draft) == shorter
    assert extract(draft, previous="A player reported lag.") is None
    for text in ["", "one sentence", "incomplete\n\n", "a\n\nb\n\nc"]:
        assert extract(text) is None
    row = dict(unit_id="review", draft=draft, support=["source"], contrary=[])
    query = edition(subject="Game", units=[row], evidence={"source": {}})
    for invalid in [{"neighbor": shorter}, {"review": "reported lag."}]:
        with pytest.raises(ValueError, match="Shorter wording"):
            review_packet(query, {"review": []}, "Review.", standalone=invalid)


@pytest.mark.parametrize(
    ("language", "correction"),
    [
        ("en", "I found the tactical choices clear."),
        ("zh-CN", "我觉得战术选择很清楚。"),
        ("zh-TW", "我覺得戰術選擇很清楚。"),
    ],
)
def test_recheck_can_move_only_the_corrected_attributed_reading(
    steam_quote: tuple[JointReportExport, Row, Row],
    language: Literal["en", "zh-CN", "zh-TW"],
    correction: str,
) -> None:
    from game_market_intel.publication.study_reading import project_reading

    original, unit, evidence = steam_quote
    key, refs = unit["unit_id"], unit["support"]
    sample = replace(
        cohort_manifest.OPENTTD,
        repair_language_finals=True,
        review_feedback_placement=True,
        compare_quote_text=True,
    )
    readings = {
        "en": "Tactical choices are clear.",
        "zh-CN": "战术选择很清楚。",
        "zh-TW": "戰術選擇很清楚。",
    }
    labels = {lang: "Steam" for lang in readings}
    units = {key: {**unit, "source_credits": labels}}
    editions: Row = {}
    flow = cohort_trial.review_passages(
        sample,
        original,
        "test-parent",
        units,
        {key: readings},
        {lang: {key: label} for lang, label in labels.items()},
        evidence,
        editions,
    )
    selected = list(readings).index(language)
    revision = 6 + 2 * selected
    step = next(flow)
    for i in (0, 3, 4, 5, revision, revision + 1):
        assert step.ordinal == sample.start + i
        question = json.loads(step.packet.wire["input"])
        (row,) = question["units"]
        reply: Row = {"edition_sha256": question["edition_sha256"]}
        if i == revision:
            with pytest.raises(ValueError, match="still in progress"):
                project_reading(
                    original,
                    "a" * 64,
                    "candidate",
                    "en",
                    editions,
                    editions["review_progress"],
                    units,
                    evidence,
                )
            reply["changes"] = [
                dict(unit_id=key, fields=[dict(field="text", text=correction)])
            ]
        else:
            verdict = "accept_supported"
            if i == 3 + selected:
                verdict = "revise_overstatement"
            elif i == revision + 1:
                assert row["draft"] == correction
                assert row["alternative_section"] == "player_feedback_themes"
                assert row["reader_visible_source_credit"] != labels[language]
                verdict = "accept_in_player_feedback"
            reply["decisions"] = {key: dict(verdict=verdict, e=refs, x="One player.")}
        response = Answer(step.packet.fingerprint, f"resp_fixture_{i}", reply)
        if i == revision + 1:
            with pytest.raises(StopIteration) as done:
                flow.send(response)
        else:
            step = flow.send(response)

    result, proof = done.value.value
    assert key not in result["first_candidate"][language]
    for other in readings.keys() - {language}:
        assert result["candidate"][other][key]["draft"] == readings[other]
        assert "repair" not in proof["final"][other]

    def project() -> None:
        view = project_reading(
            original, "a" * 64, "candidate", language, result, proof, units, evidence
        )
        assert [
            (s.key, p.text, p.supporting) for s in view.sections for p in s.paragraphs
        ] == [("player_feedback_themes", correction, tuple(refs))]
        assert view.evidence[0].locator == evidence[refs[0]]["locator"]

    other_language: Literal["en", "zh-CN"] = "zh-CN" if language == "en" else "en"
    result["candidate"][other_language][key]["draft"] += " Unreviewed."
    with pytest.raises(ValueError, match="reviewed reading"):
        project_reading(
            original,
            "a" * 64,
            "candidate",
            other_language,
            result,
            proof,
            units,
            evidence,
        )

    project()
    printed = result["candidate"][language][key]
    printed["reader_visible_source_credit"] = "Another player"
    with pytest.raises(ValueError, match="credit"):
        project()


@pytest.mark.parametrize(
    ("offer_placement", "language"),
    [(False, "zh-TW"), (True, "en"), (True, "zh-CN"), (True, "zh-TW")],
)
def test_language_final_can_accept_an_attributed_quote_in_another_chapter(
    steam_quote: tuple[JointReportExport, Row, Row],
    offer_placement: bool,
    language: Literal["en", "zh-CN", "zh-TW"],
) -> None:
    from game_market_intel.publication.study_reading import (
        StudyReading,
        project_reading,
    )

    original, unit, evidence = steam_quote
    key, refs = unit["unit_id"], unit["support"]
    assert unit["section"] == "strengths"
    sample = replace(cohort_manifest.OPENTTD, review_feedback_placement=offer_placement)
    readings = {
        "en": unit["draft"],
        "zh-CN": "一位玩家的观点。",
        "zh-TW": "一位玩家的觀點。",
    }
    labels = {
        "en": "One Steam player",
        "zh-CN": "一位 Steam 玩家",
        "zh-TW": "一位 Steam 玩家",
    }
    unit = {**unit, "source_credits": labels}
    units = {key: unit}
    remaining = tuple(
        s for s in original.report.sections if s.section_id != "player_feedback_themes"
    )
    no_target = original.model_copy(
        update={"report": original.report.model_copy(update={"sections": remaining})}
    )
    assert not can_review_feedback_placement(
        no_target, unit, evidence, language, labels[language]
    )
    assert not can_review_feedback_placement(
        original, unit, evidence, language, "Other speaker"
    )
    baseline = {
        lang: edition(
            language=lang,
            units=[dict(unit_id=key, reading=text, fact_ids=refs)],
        )
        for lang, text in readings.items()
    }
    flow = cohort_trial.review_passages(
        sample,
        original,
        "test-parent",
        units,
        {key: readings},
        {lang: {key: label} for lang, label in labels.items()},
        evidence,
        {"baseline": baseline},
    )
    step = next(flow)
    selected = {"en": 76, "zh-CN": 77, "zh-TW": 78}[language]
    for ordinal in (73, 76, 77, 78):
        assert step.ordinal == ordinal
        packet = json.loads(step.packet.wire["input"])
        (row,) = packet["units"]
        if ordinal == 73:
            assert row.get("eligible_sections") == (
                ["strengths", "player_feedback_themes"] if offer_placement else None
            )
        offered = ordinal != 73 and offer_placement
        assert ("alternative_section" in row) == offered
        move = dict(
            verdict="accept_in_player_feedback",
            e=refs,
            x="Suitable as individual feedback.",
        )
        reply = {"edition_sha256": packet["edition_sha256"], "decisions": {key: move}}
        if not offered:
            with pytest.raises(ValidationError):
                step.packet.validate(reply)
        else:
            assert row["alternative_section"] == "player_feedback_themes"
            with pytest.raises(ValidationError):
                step.packet.validate(
                    {**reply, "decisions": {key: {**move, "e": ["other"]}}}
                )
        if ordinal != selected or not offered:
            # The free explanation alone cannot move this passage.
            action = (
                "revise_outside_section" if ordinal == selected else "accept_supported"
            )
            reply["decisions"] = {key: {**move, "verdict": action}}
        answer = Answer(step.packet.fingerprint, f"resp_fixture_{ordinal}", reply)
        if ordinal == 78:
            with pytest.raises(StopIteration) as finished:
                flow.send(answer)
        else:
            step = flow.send(answer)
    editions, proof = finished.value.value
    for lang in readings.keys() - {language}:
        assert proof["final"][lang]["locations"][key] == {
            "action": "retain",
            "section": "strengths",
        }
        assert editions["candidate"][lang][key]["draft"] == readings[lang]
    location = proof["final"][language]["locations"][key]
    if not offer_placement:
        assert location["action"] == "exclude"
        assert key not in editions["candidate"][language]
        return
    assert location == {"action": "retain", "section": "player_feedback_themes"}

    def read() -> StudyReading:
        return project_reading(
            original, "a" * 64, "candidate", language, editions, proof, units, evidence
        )

    view = read()
    assert [
        (s.key, p.text, p.supporting, p.credit)
        for s in view.sections
        for p in s.paragraphs
    ] == [("player_feedback_themes", readings[language], tuple(refs), labels[language])]
    assert view.evidence[0].locator == evidence[refs[0]]["locator"]
    assert baseline[language]["units"][0]["reading"] == readings[language]
    editions["candidate"][language][key]["draft"] += " Unreviewed."
    with pytest.raises(ValueError, match="reviewed reading"):
        read()


@pytest.mark.parametrize(
    "sample",
    [
        replace(valley_review_manifest.SAMPLE, review_localized_quotes=True),
        replace(valley_review_manifest.SAMPLE, review_feedback_placement=True),
        replace(valley_review_manifest.SAMPLE, attribute_critic_analysis=True),
        replace(valley_review_manifest.SAMPLE, compare_quote_text=True),
    ],
)
def test_new_protocol_cannot_claim_an_existing_hosted_manifest(
    sample: cohort_manifest.Sample,
) -> None:
    from datetime import UTC, datetime
    from unittest.mock import Mock
    from uuid import UUID

    from game_market_intel.services.cohort_study import resume

    study, authorize, lookup = Mock(), Mock(), Mock()
    with pytest.raises(ValueError, match="no registered accounting manifest"):
        resume(
            study,
            sample,
            UUID(int=1),
            datetime.now(UTC),
            lookup,
            authorize,
            {},
            sample.start,
            preview=False,
        )
    authorize.assert_called_once_with()
    study.factory.assert_not_called()
    lookup.assert_not_called()


def test_mixed_revision_keeps_whole_and_locale_edit_scopes_separate() -> None:
    request = edition(units=[{"unit_id": "quote"}, {"unit_id": "finding"}])
    initial = {"en": "EN old", "zh-CN": "简原文", "zh-TW": "繁原文"}
    previous = {"quote": initial.copy(), "finding": initial.copy()}
    triple = {"en": "EN revised", "zh-CN": "简修订", "zh-TW": "繁修訂"}
    quote = dict(
        unit_id="quote", corrected={"en": "EN new", "zh-CN": None, "zh-TW": None}
    )
    finding = dict(unit_id="finding", edits=[dict(field="text", readings=triple)])
    response = dict(edition_sha256=request["edition_sha256"], items=[quote, finding])
    scope = {"quote": ["en"]}

    revised, errors = localized_quote_review.edited_readings(
        response, request, previous, scope
    )
    assert revised == {"quote": {**initial, "en": "EN new"}, "finding": triple}
    assert not errors and previous["quote"] == previous["finding"] == initial

    wrong_kind = {**finding, "unit_id": "quote"}
    revised, errors = localized_quote_review.edited_readings(
        {**response, "items": [wrong_kind, finding]}, request, previous, scope
    )
    assert revised == {"quote": initial, "finding": triple}
    assert set(errors["quote"]) == {"en"}
    for invalid in (
        {**response, "edition_sha256": "f" * 64},
        {**response, "items": [finding, finding]},
        {**response, "items": [{**quote, "unit_id": "foreign"}, finding]},
    ):
        with pytest.raises(ValueError, match="changed its scope"):
            localized_quote_review.edited_readings(invalid, request, previous, scope)


@pytest.mark.parametrize(
    ("first_action", "second_action", "legacy", "missing_reading", "steps"),
    [
        ("revise", "accept", False, False, [0, 1, 2, 3, 4, 5]),
        ("revise", "omit", False, False, [0, 1, 2]),
        ("omit", None, False, False, [0]),
        ("revise", None, True, False, [0]),
        ("revise", None, False, True, [0]),
    ],
)
def test_unsupported_steam_wording_gets_at_most_one_independently_reviewed_rewrite(
    steam_quote: tuple[JointReportExport, Row, Row],
    first_action: Literal["revise", "omit"],
    second_action: Literal["accept", "omit"] | None,
    legacy: bool,
    missing_reading: bool,
    steps: list[int],
) -> None:
    original, unit, evidence = steam_quote
    key = unit["unit_id"]
    refs = unit["support"]
    sample = replace(cohort_manifest.VALLEY, shared=(), title="Fixture", unit_count=1)
    seed = edition(subject=sample.title, units=[unit], evidence=evidence)
    initial, _ = review_packet(seed, {key: []}, "Shared input")
    readings = {
        "en": "I found the tactical choices clear.",
        "zh-CN": "我觉得战术选择很清晰。",
        "zh-TW": None if missing_reading else "我覺得戰術選擇很清晰。",
    }
    revised = {
        "en": "One player found the tactical choices clear.",
        "zh-CN": "一位玩家觉得战术选择很清晰。",
        "zh-TW": "一位玩家覺得戰術選擇很清晰。",
    }
    baseline = {
        lang: edition(
            language=lang,
            units=[
                dict(unit_id=key, original=unit["draft"], reading=text, fact_ids=refs)
            ],
        )
        for lang, text in readings.items()
    }

    def shared() -> cohort_trial.Flow:
        yield Awaiting(sample.previous_review, initial)
        raise AssertionError("No shared model call is due.")

    flow = cohort_trial.run(
        sample, shared(), [], original, {"baseline": baseline}, replay_sc97=legacy
    )
    step = next(flow)
    seen = []
    while True:
        offset = step.ordinal - sample.start
        seen.append(offset)
        packet = json.loads(step.packet.wire["input"])
        reply: Row = {"edition_sha256": packet["edition_sha256"]}
        if offset == 1:
            assert packet["evidence"] == evidence
            reply["items"] = [
                dict(unit_id=key, edits=[dict(field="text", readings=revised)])
            ]
        else:
            (row,) = packet["units"]
            assert row["unit_id"] == key and row["evidence"] == evidence
            if offset == 2:
                assert row["draft"] == revised
            if offset >= 3:
                assert row["draft"] == revised[list(readings)[offset - 3]]
            action = {0: first_action, 2: second_action}.get(offset, "accept")
            reason = "supported" if action == "accept" else "unsupported"
            if legacy:
                vote: Row = dict(
                    action=action,
                    reason=reason,
                    evidence_ids=refs,
                    explanation="Scoped fixture verdict.",
                    duplicate_of=None,
                )
            else:
                vote = dict(
                    verdict=f"{action}_{reason}", e=refs, x="Scoped fixture verdict."
                )
            reply["decisions"] = {key: vote}
        answer = Answer(step.packet.fingerprint, f"resp_test_{offset}", reply)
        try:
            step = flow.send(answer)
        except StopIteration as done:
            editions, _ = done.value
            break
    assert seen == steps
    for lang, body in editions["candidate"].items():
        if second_action == "accept":
            assert body[key]["draft"] == revised[lang] and body[key]["support"] == refs
        else:
            assert not body


@pytest.mark.parametrize(
    ("source_wording", "language", "display"),
    [
        ("My friend got disconnected.", "schinese", "One player reports a disconnect."),
        ("朋友掉线了。", "schinese", "朋友掉線了。"),
        ("朋友掉线了。", None, "One player reports a disconnect."),
    ],
)
def test_uncertain_original_or_reader_language_preserves_individual_attribution(
    source_wording: str, language: str | None, display: str
) -> None:
    unit = dict(
        unit_id="claim-feedback",
        classification="quotation",
        support=["fact-a"],
        contrary=[],
    )
    evidence = {
        "fact-a": dict(
            stream="steam_reviews", statement=source_wording, language=language
        )
    }
    reading = dict(original="朋友掉线了。", reading=display)
    label = credit(
        unit, evidence, "en", reading, use_source_statement=True, paraphrased=True
    )
    assert label == "Paraphrase of one Steam player's comment"


@pytest.mark.parametrize("compact", [False, True])
def test_single_verdict_still_requires_all_acceptance_evidence(compact: bool) -> None:
    unit = dict(unit_id="item", support=["for"], contrary=["against"])
    query = edition(subject="Game", units=[unit], evidence={"for": {}, "against": {}})
    options: dict[str, list[str]] = {"item": []}
    old, bound = review_packet(query, options, "Review.")
    packet, current = review_packet(
        query, options, "Review.", independent_passages=True, compact=compact
    )
    assert bound == current
    assert old.fingerprint != packet.fingerprint
    assert packet.wire["max_output_tokens"] == (16384 if compact else 8192)
    row = dict(
        verdict="accept_supported", x="Both roles checked.", e=["for", "against"]
    )
    response = dict(edition_sha256=bound["edition_sha256"], decisions={"item": row})

    def partition() -> tuple[Row, dict[str, str]]:
        value = packet.validate(response).model_dump(mode="json", by_alias=True)
        return partition_checked_votes(old.validate(passage_vote.expand(value)), bound)

    votes, errors = partition()
    assert not errors and votes["item"]["action"] == "accept"
    for invalid in (
        "omit_supported",
        "revise_supported",
        "accept_unsupported",
        "duplicate",
    ):
        row["verdict"] = invalid
        with pytest.raises(ValidationError):
            partition()
    row.update(verdict="revise_missing_qualification", e=["for"])
    votes, errors = partition()
    assert not errors and votes["item"]["reason"] == "missing_qualification"
    row.update(verdict="accept_supported", e=["for"])
    assert "item" in partition()[1]
    row["e"] = ["another-item"]
    with pytest.raises(ValidationError):
        partition()


def test_source_names_follow_the_cited_review_and_all_finding_refs() -> None:
    original = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    assert original.critic_evidence
    facts = {f.fact_id: f for f in original.report.structured_facts}
    media = [
        c
        for c in original.report.report_claims
        if c.classification == "observation"
        and len(c.fact_ids) == 1
        and facts[c.fact_ids[0]].kind == "critic_entry"
    ]
    assert len(media) >= 2
    units: Row = {}
    evidence: Row = {}
    for c in media:
        fact = facts[c.fact_ids[0]]
        units[c.claim_id] = dict(
            classification=c.classification, support=list(c.fact_ids), contrary=[]
        )
        evidence[fact.fact_id] = fact.model_dump(mode="json")
    steam = [
        f for f in facts.values() if f.stream == "steam_reviews" and f.model_eligible
    ]
    a, b = steam[:2]
    refs = [f"e-0-{f.fact_id}" for f in (a, b)]
    units["f-feedback"] = dict(support=refs[:1], contrary=refs[1:])
    for ref, f in zip(refs, (a, b), strict=True):
        evidence[ref] = dict(
            original_fact_id=f.fact_id,
            source_id=f"s-0-{f.source_id}",
            locator=f.locator,
            subject_id="subject-0",
            model_allowed=True,
        )
    labels = review_credits(original, units, evidence)
    for c in media:
        f = facts[c.fact_ids[0]]
        index = int(f.locator.removeprefix("/reviews/"))
        name = original.critic_evidence.projection.reviews[index].outlet_name
        assert all(name in text and "OpenCritic" in text for text in labels[c.claim_id])
    assert all("Steam" in text for text in labels["f-feedback"])
    evidence[media[0].fact_ids[0]]["locator"] = "/reviews/invalid"
    evidence[refs[1]]["subject_id"] = "subject-1"
    labels = review_credits(original, units, evidence)
    assert media[0].claim_id not in labels
    assert "f-feedback" not in labels


def test_critic_analysis_credit_preserves_the_report_author_and_single_source(
    steam_quote: tuple[JointReportExport, Row, Row],
) -> None:
    from game_market_intel.research_reports.quality_pair.content import (
        claim_unit,
        source_record,
    )

    original = steam_quote[0]
    assert original.critic_evidence
    fact = next(
        f
        for f in original.report.structured_facts
        if f.kind == "critic_entry" and f.model_eligible
    )
    index = int(fact.locator.removeprefix("/reviews/"))
    review = original.critic_evidence.projection.reviews[index]
    source = next(
        s for s in original.report.source_records if s.source_id == fact.source_id
    )
    claims = original.report.report_claims
    observed = next(c for c in claims if c.fact_ids == (fact.fact_id,))
    analysis = observed.model_copy(
        update={
            "classification": "analysis_inference",
            "statement": "A bounded interpretation.",
        }
    )
    substituted = tuple(analysis if c == observed else c for c in claims)
    report = original.report.model_copy(update={"report_claims": substituted})
    original = original.model_copy(update={"report": report})
    key, ref = analysis.claim_id, fact.fact_id
    unit = claim_unit(analysis)
    record = source_record(fact, source)
    name = review.outlet_name
    expected = {
        "en": f"Report analysis of a review by {name} via OpenCritic",
        "zh-CN": f"报告分析，依据 OpenCritic 收录的 {name} 评价",
        "zh-TW": f"報告分析，依據 OpenCritic 收錄的 {name} 評價",
    }
    wording = {"en": analysis.statement, "zh-CN": "一项解读。", "zh-TW": "一項解讀。"}
    for current in (False, True):
        sample = replace(
            cohort_manifest.FACTORIO, unit_count=1, attribute_critic_analysis=current
        )
        baselines = {
            lang: edition(
                language=lang, units=[dict(unit_id=key, fact_ids=[ref], reading=text)]
            )
            for lang, text in wording.items()
        }
        old = {"subject": sample.title, "units": [{**unit, "evidence": {ref: record}}]}
        units, readings, credits, evidence = cohort_trial.common_material(
            sample, original, old, baselines
        )
        assert evidence == {ref: record}
        for lang, label in expected.items():
            (printed,) = baselines[lang]["units"]
            assert printed["reading"] == readings[key][lang]
            assert printed["fact_ids"] == [ref]
            assert printed["reader_visible_source_credit"] == credits[lang][key]
            assert units[key]["source_credits"][lang] == credits[lang][key]
            if current:
                assert credits[lang][key] == label
            else:
                assert name not in credits[lang][key]

        flow = cohort_trial.review_passages(
            sample,
            original,
            "parent",
            units,
            readings,
            credits,
            evidence,
            {"baseline": baselines},
        )
        step = next(flow)
        for ordinal in (79, 82, 83, 84):
            assert step.ordinal == ordinal
            material = json.loads(step.packet.wire["input"])
            (submitted,) = material["units"]
            (bound_ref,) = submitted["evidence"]
            assert bound_ref == ref
            supplied = submitted["evidence"][ref]
            if current:
                assert supplied["critic_review"] == json.loads(fact.statement)
                assert supplied["critic_review"]["snippet"] == review.snippet
                assert "statement" not in supplied
                assert "critic_review.snippet" in step.packet.wire["instructions"]
            else:
                assert supplied == record
                assert "critic_review.snippet" not in step.packet.wire["instructions"]
            vote = dict(
                verdict="omit_unsupported" if ordinal == 83 else "accept_supported",
                e=[ref],
                x="Independent assessment of this wording.",
            )
            reply = {
                "edition_sha256": material["edition_sha256"],
                "decisions": {key: vote},
            }
            with pytest.raises(ValidationError):
                step.packet.validate(
                    {**reply, "decisions": {key: {**vote, "e": ["different"]}}}
                )
            answer = Answer(step.packet.fingerprint, "resp_fixture", reply)
            if ordinal == 84:
                with pytest.raises(StopIteration) as done:
                    flow.send(answer)
            else:
                step = flow.send(answer)
        candidates = done.value.value[0]["candidate"]
        assert candidates["en"][key]["draft"] == wording["en"]
        assert candidates["zh-TW"][key]["draft"] == wording["zh-TW"]
        assert key not in candidates["zh-CN"]
        assert evidence == {ref: record}
    for change in ({"locator": "/reviews/unrelated"}, {"statement": "Another review."}):
        with pytest.raises(ValueError, match="permitted saved entry"):
            critic_review_evidence(original, {ref: record | change})
        assert key not in review_credits(
            original,
            {key: unit},
            {ref: record | change},
            attribute_critic_analysis=True,
        )
    for altered_unit in (
        unit | {"draft": "Unverified reading."},
        unit | {"support": [ref, "other"]},
        unit | {"contrary": ["other"]},
    ):
        assert key not in review_credits(
            original,
            {key: altered_unit},
            {ref: record},
            attribute_critic_analysis=True,
        )
    assert (
        credit(unit, {ref: record}, "en", {}, attribute_critic_analysis=True)
        == "Report analysis"
    )
