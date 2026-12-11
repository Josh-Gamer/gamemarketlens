"""One original comment, one replaceable location and an immutable vote chain."""

from copy import deepcopy

import pytest

from game_market_intel.api.bff_quality_study import StudyCommand, _wording
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    attribution_finals as attribution,
)
from game_market_intel.research_reports.quality_pair import qualified_feedback as batch
from game_market_intel.research_reports.quality_pair import save_feedback_final as old
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.services.scoped_edition import corrected_edition


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "other-source",
        "opening",
        "credit",
        "accepted",
        "moved",
        "other-reason",
        "new-target",
        "lost-paragraph",
        "other-draft",
        "wrong-ref",
        "wrong-hash",
    ],
)
def test_complete_rendering_does_not_displace_other_feedback(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    key, ref = old.KEY, attribution.SAVE_REF
    raw, prior, proposed = "Steam: my own save.", "My save.", "Steam: my own save."
    monkeypatch.setattr(batch, "SOURCE", canonical_sha256("".join(raw.split())))
    monkeypatch.setattr(old, "WORDING", canonical_sha256(prior))
    monkeypatch.setattr(batch, "WORDING", canonical_sha256(proposed))
    original: Row = {
        "unit_id": key,
        "section": old.SECTION,
        "classification": "quotation",
        "support": [ref],
        "contrary": [],
        "reader_visible_source_credit": "One Steam player",
        "original_wording_sha256": canonical_sha256(raw),
        "draft": prior,
    }
    selected = {key: original}
    evidence: Row = {
        ref: dict(
            stream="steam_reviews",
            kind="player_text",
            statement=raw,
            language="schinese",
            polarity="negative",
        )
    }
    accepted = [attribution.FINDING] + [f"item-{n}" for n in range(19)]
    published: Row = {k: {"section": "review", "draft": "Other text"} for k in accepted}
    vote: Row = {
        "action": "revise",
        "reason": "missing_qualification",
        "evidence_ids": [ref],
    }
    decisions: Row = {k: {"action": "accept"} for k in accepted}
    decisions[key] = vote
    locations: Row = {k: {"action": "retain"} for k in accepted}
    locations[key] = {"action": "exclude"}
    for k in [attribution.SAVES[0], *(f"omitted-{i}" for i in range(5))]:
        decisions[k] = {"action": "omit"}
        locations[k] = {"action": "exclude"}
    original_final = {"decisions": decisions, "locations": locations}
    if fault == "other-source":
        evidence[ref]["statement"] = "Another save."
        original["original_wording_sha256"] = canonical_sha256("Another save.")
    elif fault == "opening":
        proposed = prior
    elif fault == "credit":
        original["reader_visible_source_credit"] = ""
    elif fault == "accepted":
        vote["action"] = "accept"
    elif fault == "moved":
        original["section"] = "executive_summary"
    elif fault == "other-reason":
        vote["reason"] = "unsupported"
    elif fault == "new-target":
        selected["other"] = original
    elif fault == "lost-paragraph":
        published.pop(accepted[-1])
    elif fault == "other-draft":
        original["draft"] = proposed
    elif fault == "wrong-ref":
        original["support"] = ["another-player"]
    elif fault == "wrong-hash":
        original["original_wording_sha256"] = "e" * 64

    args = (selected, evidence, original_final, published, proposed)
    if fault:
        with pytest.raises(ValueError):
            batch.prepare(*args)
        return
    before = deepcopy(args)
    subset, sources, lineage = batch.prepare(*args)
    assert args == before
    assert subset == {key: {**original, "draft": proposed}}
    assert sources == evidence
    assert lineage["old_final"] == 154
    assert lineage["untouched_count"] == 26
    assert lineage["untouched_sha256"] == canonical_sha256(
        {k: v for k, v in decisions.items() if k != key}
    )
    material: Row = dict(
        selected=subset,
        published=published,
        first_final=original_final,
        units={k: {} for k in decisions},
        baseline={},
    )
    result: Row = dict(
        **lineage,
        errors={},
        decisions={key: {"action": "accept", "evidence_ids": [ref]}},
        locations={key: {"action": "retain", "section": old.SECTION}},
        retained={
            key: dict(
                section=old.SECTION,
                text=proposed,
                sha256=canonical_sha256(proposed),
                credit=original["reader_visible_source_credit"],
                evidence=[ref],
            )
        },
    )
    editions, _ = corrected_edition(batch.FINAL, material, result)
    assert editions["candidate"]["zh-TW"] == {**published, **subset}
    for field, changed in (
        ("text", prior),
        ("credit", "The developer"),
        ("evidence", ["other"]),
    ):
        wrong = deepcopy(result)
        wrong["retained"][key][field] = changed
        with pytest.raises(ValueError):
            corrected_edition(batch.FINAL, material, wrong)
    assert args == before


def test_fixed_operation_and_original_qualification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert tuple(batch.RECEIPTS) == (132, 150, 154)
    assert len(batch.NODES) == 1
    node = batch.FINAL.node
    assert node.operation != old.FINAL.node.operation
    assert (node.ordinal, node.output_cap, node.reserve, node.language) == (
        191,
        16384,
        242788000,
        "zh-TW",
    )
    assert batch.PREVIEW == 192
    for number in (node.ordinal, batch.PREVIEW):
        StudyCommand.model_validate({"ordinal": str(number), "experiment": "followup"})
        with pytest.raises(ValueError):
            _wording(number, "unbound text")
    monkeypatch.setattr(old, "approved_wording", lambda value: {"narrowed": value})
    monkeypatch.setattr(batch, "WORDING", canonical_sha256("full"))
    assert _wording(192, "parent\nfull") == {"narrowed": "parent", "complete": "full"}
    with pytest.raises(ValueError):
        StudyCommand.model_validate({"ordinal": "0192", "experiment": "followup"})
