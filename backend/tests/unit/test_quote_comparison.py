"""A copied phrase can still change meaning. Reviewers see both complete texts."""

import json

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.quality_pair import (
    cohort_manifest,
    cohort_trial,
    first_edition_manifest,
    quote_comparison_v1,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import (
    decision_input,
)

SOURCE = "我没说我的队友退出了，我说我的游戏崩溃了。"
READING = "我沒說我的隊友退出了，我說我的遊戲崩潰了。"


def _restore(parts: list[str | list[str]], side: int) -> str:
    return "".join(p if isinstance(p, str) else p[side] for p in parts)


@pytest.mark.parametrize(
    "reading",
    [
        READING,
        READING.replace("沒", ""),
        READING.replace("我的", "她的", 1),
        READING.replace("隊友", "朋友"),
        "🎮 " + READING + "！",
    ],
)
def test_literal_alignment_preserves_every_edit_and_repeated_word(reading: str) -> None:
    parts = quote_comparison_v1.compare(SOURCE, reading)
    assert _restore(parts, 0) == SOURCE
    assert _restore(parts, 1) == reading
    if reading == READING:
        assert sum(p.count("我的") for p in parts if isinstance(p, str)) == 2


def _unit() -> Row:
    return dict(
        unit_id="player",
        classification="quotation",
        section="player_feedback_themes",
        draft=READING,
        support=["comment"],
        contrary=[],
    )


def _query(unit: Row, stream: str = "steam_reviews") -> Row:
    fact = dict(statement=SOURCE, stream=stream, kind="player_text")
    return decision_input("Example", "parent", [unit], {"comment": fact})


@pytest.mark.parametrize("stage", ["first", "revision", "recheck", "final"])
def test_review_only_uses_the_bound_reading_and_obeys_the_verdict(stage: str) -> None:
    unit = _unit()
    key = "draft"
    if stage == "first":
        unit.update(draft=SOURCE, reader_wordings={"zh-CN": SOURCE, "zh-TW": READING})
        key = "zh-TW"
    elif stage == "revision":
        unit.update(draft={"en": None, "zh-TW": READING})
        key = "zh-TW"
    elif stage == "recheck":
        unit.update(language="zh-TW", previous_reading="A different reading.")
    query = _query(unit)
    flow = cohort_trial.independent(
        1, query, "Check meaning.", compact=stage == "final", compare_quote_text=True
    )
    packet = next(flow).packet
    material = json.loads(packet.wire["input"])
    (row,) = material["units"]
    assert "literal_comparison" not in unit
    assert "literal_comparison" not in query["units"][0]
    assert "changed referent" in packet.wire["instructions"]
    expected = quote_comparison_v1.compare(SOURCE, READING)
    assert expected and row["literal_comparison"] == {key: expected}
    assert row["evidence"] == query["evidence"]
    decision = dict(verdict="revise_unsupported", x="Recheck speaker.", e=["comment"])
    reply = dict(
        edition_sha256=material["edition_sha256"], decisions={"player": decision}
    )
    with pytest.raises(ValidationError):
        wrong = {**decision, "e": ["other"]}
        packet.validate({**reply, "decisions": {"player": wrong}})
    with pytest.raises(StopIteration) as stopped:
        flow.send(Answer(packet.fingerprint, "response", reply))
    votes, errors = stopped.value.value
    assert not errors and votes["player"]["action"] == "revise"
    assert votes["player"]["evidence_ids"] == ["comment"]


def test_no_annotation_for_other_evidence_or_unrelated_or_unbounded_text() -> None:
    for query in (
        _query(_unit(), "critic_reviews"),
        _query({**_unit(), "classification": "analysis_inference"}),
        _query({**_unit(), "draft": "An unrelated translated account."}),
        _query({**_unit(), "draft": SOURCE}),
    ):
        assert quote_comparison_v1.for_review(query, "Check") == (query, "Check")
    assert not quote_comparison_v1.compare("a" * 513, "a" * 512)
    assert not quote_comparison_v1.compare("abcd" * 30, "abcX" * 30)
    with pytest.raises(ValueError, match="supplied literal comparison"):
        quote_comparison_v1.for_review(
            _query({**_unit(), "literal_comparison": ["forged"]}), "Check"
        )


def test_closed_manifests_and_legacy_ballots_keep_the_original_request() -> None:
    for sample in (*cohort_manifest.SAMPLES, *first_edition_manifest.SAMPLES):
        assert not sample.compare_quote_text
    query = _query(_unit())
    for replay in (False, True):
        old = cohort_trial.independent(1, query, "Check", replay_sc97=replay)
        old_packet = next(old).packet
        assert "literal_comparison" not in old_packet.wire["input"]
        new = cohort_trial.independent(
            1, query, "Check", replay_sc97=replay, compare_quote_text=True
        )
        current = next(new).packet
        assert (current.fingerprint == old_packet.fingerprint) == replay
        assert current.wire["max_output_tokens"] == old_packet.wire["max_output_tokens"]
        assert current.wire["text"] == old_packet.wire["text"]
