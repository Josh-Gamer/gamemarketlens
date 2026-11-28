"""Exercise both bound calls without an outbound provider or a new report."""

import json

import pytest

from game_market_intel.research_reports.quality_pair import postreview
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.storage.postgresql.postreview_upgrade import FIRST


def test_only_reviewed_ranges_and_bound_evidence_continue() -> None:
    flow = postreview.run()
    rewrite = next(flow)
    assert (rewrite.ordinal, rewrite.packet.fingerprint) == (9, FIRST)
    assert rewrite.packet.wire["max_output_tokens"] == 22528
    entries = json.loads(rewrite.packet.wire["input"])["entries"]
    patch = {key: dict.fromkeys(LANGUAGES, "Narrower test reading.") for key in entries}
    review = flow.send(Answer(FIRST, "resp_revision", patch))
    assert review.ordinal == 10 and review.packet.wire["max_output_tokens"] == 8192
    items = json.loads(review.packet.wire["input"])["items"]
    assert items.keys() == entries.keys()
    votes = {}
    for key, item in items.items():
        assert item["evidence"] == entries[key]["evidence"]
        for language, reading in item["readings"].items():
            if key == "finding-4":
                assert reading == {
                    **entries[key]["prior_readings"][language],
                    "rationale": patch[key][language],
                }
            else:
                assert reading == patch[key][language]
        votes[key] = {
            lang: {
                "verdict": "exclude" if lang == "zh-TW" else "accept",
                "reason": "Checked original evidence.",
                "evidence_ids": list(item["evidence"]),
            }
            for lang in LANGUAGES
        }
    with pytest.raises(StopIteration) as stop:
        flow.send(Answer(review.packet.fingerprint, "resp_review", votes))
    editions, outcome = stop.value.value
    assert editions == {} and outcome["rewrites"] == patch
    assert outcome["decisions"] == votes


@pytest.mark.parametrize("error", ["missing_language", "wrong_fact", "same_response"])
def test_reject_incomplete_or_misattributed_output(error: str) -> None:
    flow = postreview.run()
    first = next(flow)
    entries = json.loads(first.packet.wire["input"])["entries"]
    patch = {k: dict.fromkeys(LANGUAGES, "Reading.") for k in entries}
    if error == "missing_language":
        del patch["finding-4"]["zh-CN"]
        with pytest.raises(ValueError):
            flow.send(Answer(first.packet.fingerprint, "resp_first", patch))
        return
    second = flow.send(Answer(first.packet.fingerprint, "resp_first", patch))
    votes = {
        k: {
            lang: dict(
                verdict="accept",
                reason="Verified.",
                evidence_ids=list(item["evidence"]),
            )
            for lang in LANGUAGES
        }
        for k, item in entries.items()
    }
    if error == "wrong_fact":
        votes["claim-a0367c894c6d"]["en"]["evidence_ids"] = ["fact-37dd5313fde4"]
    with pytest.raises(ValueError):
        flow.send(
            Answer(
                second.packet.fingerprint,
                "resp_first" if error == "same_response" else "resp_second",
                votes,
            )
        )
