"""The second-game comparison keeps one reader location and one financial identity."""

import json
from copy import deepcopy

import pytest

from game_market_intel.research_reports.quality_pair import openttd_manifest as study
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import (
    final_locations,
    review,
)


def test_separate_manifest_bounds_shared_and_incremental_fees() -> None:
    assert [n.ordinal for n in study.NODES] == list(range(24, 34))
    assert len({n.operation for n in study.NODES}) == 10
    assert sum(n.reserve for n in study.NODES) == study.MAXIMUM_NANO_USD
    assert [n.ordinal for n in study.NODES if n.arm == "shared"] == [24, 26, 27]
    assert [n.ordinal for n in study.NODES if n.gate is not None] == [29, 30]


@pytest.mark.parametrize("retained", ["feedback", "summary"])
def test_final_vote_conserves_an_independent_verified_reader_location(
    retained: str,
) -> None:
    data: list[Row] = [
        dict(
            unit_id=k,
            section=s,
            classification="quotation",
            draft=t,
            support=["fact-a"],
            contrary=[],
        )
        for k, s, t in (
            ("feedback", "player_feedback_themes", "A player's observation."),
            ("summary", "executive_summary", "A player's observation."),
            ("other", "strengths", "A different observation."),
        )
    ]
    units = {r["unit_id"]: r for r in data}
    full = edition(subject="Example", units=data, evidence={"fact-a": {}})
    gen = review(31, full, units, "English")
    request = next(gen).packet
    received = json.loads(request.wire["input"])
    choices = {
        u["unit_id"]: u["eligible_duplicate_locations"] for u in received["units"]
    }
    assert choices == {"feedback": ["summary"], "summary": ["feedback"], "other": []}
    votes = {
        k: dict(
            action="accept",
            reason="supported",
            duplicate_of=None,
            evidence_ids=["fact-a"],
            explanation="Independent evidence.",
        )
        for k in units
    }
    duplicate = next(k for k in ("feedback", "summary") if k != retained)
    votes[duplicate].update(action="omit", reason="duplicate", duplicate_of=retained)
    raw = dict(edition_sha256=received["edition_sha256"], decisions=votes)
    invalid = deepcopy(raw)
    invalid["decisions"]["other"].update(
        action="omit", reason="duplicate", duplicate_of="feedback"
    )
    with pytest.raises(ValueError):
        request.validate(invalid)
    with pytest.raises(StopIteration) as finished:
        gen.send(Answer(request.fingerprint, "resp_offline", raw))
    checked, errors = finished.value.value
    result = final_locations(units, units, checked, errors)
    assert set(result["published"]) == {retained, "other"}
    assert result["locations"][duplicate] == {
        "action": "duplicate",
        "retained": retained,
        "section": units[retained]["section"],
    }
    with pytest.raises(ValueError, match="exactly one"):
        final_locations(units, units, {retained: checked[retained]}, {})

    # When the only accepted paragraph has a different attribution, it cannot
    # stand in for the removed copy, even with identical prose and references.
    localized = deepcopy(units)
    localized[duplicate]["reader_visible_source_credit"] = "Translated player comment"
    localized[retained]["reader_visible_source_credit"] = "Original player comment"
    with pytest.raises(ValueError, match="no retained duplicate destination"):
        final_locations(units, localized, checked, errors)
    both = {**checked, duplicate: {**checked[retained], "duplicate_of": None}}
    separate = final_locations(units, localized, both, errors)
    assert set(separate["published"]) == set(units)
