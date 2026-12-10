"""The previous wording is immutable. A comparison never overrides a returned vote."""

import json
from copy import deepcopy

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_quality_study import StudyCommand, _wording
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    attribution_finals,
    literal_feedback,
    qualified_feedback,
    save_feedback_final,
    scoped_passage_finals,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.services.scoped_edition import corrected_edition


def test_separate_receipt_and_exact_full_wording() -> None:
    new = literal_feedback.FINAL.node
    assert literal_feedback.RECEIPTS.keys() == {132, 150, 154, 191}
    assert new.operation != qualified_feedback.FINAL.node.operation
    assert (new.ordinal, new.language, new.reserve, new.output_cap) == (
        193,
        "zh-TW",
        242788000,
        16384,
    )
    assert literal_feedback.ROOT != qualified_feedback.ROOT
    for number in (new.ordinal, literal_feedback.PREVIEW):
        StudyCommand.model_validate({"ordinal": str(number), "experiment": "followup"})
        with pytest.raises(ValueError):
            _wording(number, "parent\nchanged")


@pytest.mark.parametrize("accepted", [True, False])
def test_identical_source_and_draft_require_a_fresh_independent_vote(
    monkeypatch: pytest.MonkeyPatch, accepted: bool
) -> None:
    src, draft = "steam 上找不到我的记录。", "Steam 上找不到我的記錄。"
    key, ref = save_feedback_final.KEY, attribution_finals.SAVE_REF
    final = literal_feedback.FINAL
    monkeypatch.setattr(qualified_feedback, "WORDING", canonical_sha256(draft))
    monkeypatch.setattr(
        qualified_feedback, "SOURCE", canonical_sha256("".join(src.split()))
    )
    units: Row = {
        key: dict(
            unit_id=key,
            classification="quotation",
            section=save_feedback_final.SECTION,
            draft=draft,
            support=[ref],
            contrary=[],
            reader_visible_source_credit="One Steam player",
            original_wording_sha256=canonical_sha256(src),
        )
    }
    facts: Row = {
        ref: dict(
            stream="steam_reviews",
            kind="player_text",
            statement=src,
            language="schinese",
            polarity="negative",
        )
    }
    visible = [attribution_finals.FINDING, *(f"other-{i}" for i in range(19))]
    published = {k: {"section": "other", "draft": k} for k in visible}
    decisions: Row = {k: {"action": "accept"} for k in visible}
    locations: Row = {k: {"action": "retain"} for k in visible}
    for i in range(6):
        decisions[f"excluded-{i}"] = {"action": "omit"}
        locations[f"excluded-{i}"] = {"action": "exclude"}
    decisions[key] = {"action": "revise", "reason": "unsupported"}
    locations[key] = {"action": "exclude"}
    result = {"decisions": decisions, "locations": locations}
    before = deepcopy((units, facts, result, published))
    for wrong in (
        {"draft": "Steam 上找不到記錄。"},
        {"support": ["another"]},
        {"reader_visible_source_credit": ""},
        {"section": "summary"},
    ):
        with pytest.raises(ValueError):
            literal_feedback.prepare(
                {key: {**units[key], **wrong}}, facts, result, published, draft
            )
    selected, evidence, lineage = literal_feedback.prepare(
        units, facts, result, published, draft
    )
    assert lineage["old_final"] == 191 and lineage["untouched_count"] == 26
    flow = scoped_passage_finals.review(
        final,
        selected,
        evidence,
        lineage,
        assessment=qualified_feedback.ASSESSMENT,
        compare_quote_text=True,
        require_valid_votes=True,
    )
    step = next(flow)
    assert step.ordinal == 193
    packet = step.packet
    material = json.loads(packet.wire["input"])
    (item,) = material["units"]
    parts = item["literal_comparison"]["draft"]
    for index, text in enumerate((src, draft)):
        assert "".join(p if isinstance(p, str) else p[index] for p in parts) == text
    assert any(isinstance(p, str) and "我的" in p for p in parts)
    assert item["evidence"][ref]["statement"] == src
    assert "changed referent" in packet.wire["instructions"]
    verdict = "accept_supported" if accepted else "revise_unsupported"
    vote = dict(verdict=verdict, e=[ref], x="Checked speaker and scope.")
    reply = dict(edition_sha256=material["edition_sha256"], decisions={key: vote})
    with pytest.raises(ValidationError):
        packet.validate({**reply, "decisions": {key: {**vote, "e": ["other"]}}})
    with pytest.raises(StopIteration) as stop:
        flow.send(Answer(packet.fingerprint, "response", reply))
    _, review = stop.value.value
    body, proof = corrected_edition(
        final,
        dict(
            selected=selected,
            published=published,
            first_final=result,
            units=dict.fromkeys(decisions),
            baseline={},
        ),
        review,
    )
    expected = {**published, **selected} if accepted else published
    assert body["candidate"]["zh-TW"] == expected
    current = proof["final"]["zh-TW"]["decisions"]
    assert current[key]["evidence_ids"] == [ref]
    assert all(current[k] == decisions[k] for k in decisions if k != key)
    assert (units, facts, result, published) == before
