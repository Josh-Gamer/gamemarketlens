"""Regression coverage for final-language deduplication and receipt isolation."""

from typing import Any

import pytest

from game_market_intel.research_reports.quality_pair import (
    reader_manifest,
    saved_manifest,
)
from game_market_intel.research_reports.quality_pair.content import edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.followup_review import (
    partition_checked_votes,
    scope_checked_votes,
)
from game_market_intel.research_reports.quality_pair.saved_reader_repair import (
    FinalReview,
)


def test_final_manifests_share_no_operations_and_have_three_fixed_reservations() -> (
    None
):
    nodes = reader_manifest.NODES
    assert [(n.ordinal, n.language) for n in nodes] == [
        (19, "en"),
        (20, "zh-CN"),
        (21, "zh-TW"),
    ]
    assert len(set(reader_manifest.REQUESTS)) == len({n.operation for n in nodes}) == 3
    assert not (
        {n.operation for n in nodes} & {n.operation for n in saved_manifest.NODES}
    )
    assert (
        sum(n.reserve for n in nodes) == reader_manifest.MAXIMUM_NANO_USD == 709932000
    )


@pytest.mark.parametrize("has_twin", [False, True])
def test_item_review_limits_duplicate_choices_to_checked_matching_text_and_evidence(
    monkeypatch: pytest.MonkeyPatch, has_twin: bool
) -> None:
    from game_market_intel.research_reports.quality_pair import reader_row_review

    plan = review()
    plan.language = "zh-CN"
    target = "alternate" if has_twin else "different"
    monkeypatch.setitem(reader_row_review.TARGETS, "zh-CN", target)
    parent = decisions(plan)
    parent.value["decisions"][target].update(
        action="revise", reason="duplicate", duplicate_of="original"
    )
    monkeypatch.setattr(reader_manifest, "REQUESTS", ("", parent.request_hash, ""))
    packet, valid = reader_row_review.prepare(plan, parent)
    assert len(valid) == 2 and target not in valid
    vote = {**parent.value["decisions"][target], "action": "omit"}
    raw = {"edition_sha256": parent.value["edition_sha256"], "decision": vote}
    if has_twin:
        assert packet.validate(raw)
    else:
        with pytest.raises(ValueError):
            packet.validate(raw)
    vote["duplicate_of"] = target
    with pytest.raises(ValueError):
        packet.validate(raw)


def review() -> FinalReview:
    def unit(key: str, loc: str, wording: str, ref: str) -> dict[str, Any]:
        return dict(
            unit_id=key,
            section=loc,
            draft=wording,
            classification="quotation",
            support=[ref],
            contrary=[],
        )

    items = [
        unit("original", "weaknesses", "One player: a slow start.", "feedback"),
        unit("alternate", "feedback", "One player: a slow start.", "feedback"),
        unit("different", "positioning", "Shop description.", "store"),
    ]
    material = edition(
        subject="Example",
        language="en",
        units=items,
        evidence={"feedback": {}, "store": {}},
    )
    by_id = {u["unit_id"]: u for u in items}
    return FinalReview(
        "en", material, by_id, {}, {}, {"alternate": "original"}, by_id, {}
    )


def decisions(p: FinalReview) -> Answer:
    packet, bound = p.packet()
    rows = {
        u["unit_id"]: dict(
            action="accept",
            reason="supported",
            duplicate_of=None,
            explanation="Independent check.",
            evidence_ids=u["support"],
        )
        for u in bound["units"]
    }
    return Answer(
        packet.fingerprint,
        "resp_test",
        {"edition_sha256": bound["edition_sha256"], "decisions": rows},
    )


@pytest.mark.parametrize(
    "reject_original,reject_alternate,location",
    [(False, False, "weaknesses"), (True, False, "feedback"), (True, True, None)],
)
def test_deduplication_requires_a_final_accepted_location(
    reject_original: bool, reject_alternate: bool, location: str | None
) -> None:
    p = review()
    response = decisions(p)
    for key, rejected in (
        ("original", reject_original),
        ("alternate", reject_alternate),
    ):
        if rejected:
            response.value["decisions"][key].update(
                action="omit",
                reason="outside_section",
                explanation=f"{key} unsuitable here.",
            )
    out = p.finish(response)
    assert len(out["locations"]) == 3 and "different" in out["published"]
    retained = [r for k, r in out["published"].items() if k != "different"]
    assert [r["section"] for r in retained] == ([] if location is None else [location])
    for key in ("original", "alternate"):
        disposition = out["locations"][key]
        if location is None:
            assert disposition == {
                "action": "exclude",
                "reason": f"{key} unsuitable here.",
            }
        else:
            assert disposition["section"] == location


def test_false_duplicate_isolated_but_unresolved_edition_cannot_publish() -> None:
    p = review()
    answer = decisions(p)
    packet, material = p.packet()
    answer.value["decisions"]["different"].update(
        action="omit", reason="duplicate", duplicate_of="original"
    )
    typed = packet.validate(answer.value)
    valid, invalid = partition_checked_votes(typed, material)
    assert valid.keys() == {"original", "alternate"} and invalid.keys() == {"different"}
    with pytest.raises(ValueError, match="matching duplicate"):
        scope_checked_votes(typed, material)
    with pytest.raises(ValueError, match="Unresolved"):
        p.finish(answer)
    answer.value["decisions"]["different"].update(
        action="accept", reason="supported", duplicate_of=None
    )
    assert len(p.finish(answer)["published"]) == 2
    answer.value["edition_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="edition or coverage"):
        p.finish(answer)


def test_final_check_binds_reused_vote_and_final_source() -> None:
    p = review()
    original = decisions(p)
    p.reused["different"] = original.value["decisions"]["different"]
    p.pending = {k: v for k, v in p.pending.items() if k != "different"}
    later = decisions(p)
    assert p.finish(later)["locations"]["different"]["section"] == "positioning"
    p.reused["different"]["evidence_ids"] = ["feedback"]
    with pytest.raises(ValueError, match="Final location"):
        p.finish(later)
