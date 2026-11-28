"""Corrected language reviews use the first decisions and bound baseline receipts."""

import json

import pytest

from game_market_intel.research_reports.quality_pair import (
    corrected_game_manifest as contract,
)
from game_market_intel.research_reports.quality_pair import (
    corrected_game_trial as trial,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import (
    final_locations,
)


def test_window_and_independent_language_inputs() -> None:
    assert [(node.ordinal, node.role, node.language) for node in contract.NODES] == [
        (34, "content_review", None),
        (35, "final_review", "en"),
        (36, "final_review", "zh-CN"),
        (37, "final_review", "zh-TW"),
    ]
    assert (
        sum(node.reserve for node in contract.NODES)
        == contract.MAXIMUM_NANO_USD
        == 946_576_000
    )
    assert len({n.operation for n in contract.NODES}) == 4
    items = {
        k: dict(
            unit_id=k,
            classification="quotation",
            section=section,
            draft="An unrelated observation."
            if k == "excluded"
            else "One player reported it.",
            support=["fact-a"],
            contrary=[],
        )
        for k, section in (
            ("summary", "executive_summary"),
            ("feedback", "player_feedback_themes"),
            ("excluded", "strengths"),
        )
    }
    votes = {k: {"action": "accept", "reason": "supported"} for k in items}
    votes["excluded"] = {"action": "omit", "reason": "unsupported"}
    localized = {
        lang: {k: {**v, "reader_visible_source_credit": lang} for k, v in items.items()}
        for lang in trial.LANGS
    }
    for i, lang in enumerate(trial.LANGS, 35):
        gen = trial.final_packet(
            lang,
            items,
            localized,
            {"fact-a": {"statement": "Example"}},
            "0" * 64,
            votes,
            {},
        )
        assert gen is not None
        req = next(gen)
        assert req.ordinal == i
        data = json.loads(req.packet.wire["input"])
        assert [u["unit_id"] for u in data["units"]] == ["summary", "feedback"]
        assert all(u["reader_visible_source_credit"] == lang for u in data["units"])
        accepted = dict(
            action="accept",
            reason="supported",
            evidence_ids=["fact-a"],
            duplicate_of=None,
            explanation="A single player's observation.",
        )
        omit = {
            **accepted,
            "action": "omit",
            "reason": "duplicate",
            "duplicate_of": "feedback",
        }
        answer = Answer(
            req.packet.fingerprint,
            "resp_offline",
            {
                "edition_sha256": data["edition_sha256"],
                "decisions": {"summary": omit, "feedback": accepted},
            },
        )
        with pytest.raises(StopIteration) as stop:
            gen.send(answer)
        decisions, invalid = stop.value.value
        assert not invalid
        result = final_locations(
            items, localized[lang], decisions, {"excluded": "Withheld at first review."}
        )
        assert list(result["published"]) == ["feedback"]
        assert result["locations"]["summary"]["retained"] == "feedback"
        assert result["locations"]["excluded"]["action"] == "exclude"
    with pytest.raises(ValueError, match="Incomplete"):
        trial.final_packet("en", items, localized, {}, "0" * 64, {}, {})


def test_wholly_excluded_first_review_does_not_schedule_a_language() -> None:
    for lang in trial.LANGS:
        assert (
            trial.final_packet(
                lang,
                {"x": {}},
                {lang: {}},
                {},
                "0" * 64,
                {},
                {"x": "No usable decision."},
            )
            is None
        )
