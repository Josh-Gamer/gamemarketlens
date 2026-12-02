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
    passage_vote,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review_packet
from game_market_intel.research_reports.quality_pair.followup_review import (
    partition_checked_votes,
)
from game_market_intel.research_reports.quality_pair.saved_game_credit import (
    credit,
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
