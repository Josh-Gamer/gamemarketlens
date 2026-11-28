"""A reviewed copy is removable only after its final cited destination exists."""

from copy import deepcopy

import pytest

from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.reader_replay import (
    CheckedEdition,
    ReaderEdit,
    repair_edition,
    source_label,
)
from game_market_intel.research_reports.strategy_contract import fingerprint


def sample() -> tuple[Row, Row, Row, CheckedEdition]:
    material = {
        "original": "A player's own experience.",
        "reading": "一位玩家的体验。",
        "fact_ids": ["fact-a"],
    }
    canonical = {
        k: dict(
            kind="quotation",
            wording_hash="verified-quote",
            refs=["fact-a"],
            credit="steam_review_en",
            section=section,
        )
        for k, section in (("copy", "executive_summary"), ("body", "strengths"))
    }
    baseline = edition(
        language="zh-CN", units=[dict(unit_id=k, **material) for k in canonical]
    )
    first: Row = dict(decisions={}, errors={})
    final: Row = {
        "decisions": {
            "copy": dict(
                action="revise", reason="missing_qualification", evidence_ids=["fact-a"]
            )
        },
        "invalid": {"body": "No retained matching duplicate."},
        "locations": {
            k: dict(action="exclude", reason="No retained location.") for k in canonical
        },
    }
    review = dict(
        original_sha256="owner-original",
        first_review=first,
        final={"zh-CN": final},
        rewrites={},
        independent_review={},
    )
    plan = CheckedEdition(
        language="zh-CN",
        original_sha256="owner-original",
        baseline_sha256=baseline["edition_sha256"],
        canonical_sha256=fingerprint(canonical),
        first_review_sha256=fingerprint(first),
        final_review_sha256=fingerprint(final),
        edits=[],
        duplicates=[("copy", "body")],
    )
    plan.edits.append(
        ReaderEdit(
            reviewed_id="copy",
            unit_id="body",
            evidence_ids=["fact-a"],
            section="strengths",
            stage="final",
            reason="missing_qualification",
        )
    )
    return baseline, review, canonical, plan


def test_annotation_restores_reviewed_text_before_deduplication() -> None:
    baseline, review, canonical, plan = sample()
    before = deepcopy((baseline, review))
    corrected = repair_edition(baseline, review, canonical, plan)
    (visible,) = corrected["units"]
    assert visible["label"] == "一位 Steam 玩家的评论 · 英文原文的译文"
    assert visible["reading"] == baseline["units"][0]["reading"]
    assert visible["fact_ids"] == ["fact-a"]
    assert corrected["locations"]["copy"] == {
        "action": "duplicate",
        "retained": "body",
        "section": "strengths",
    }
    assert (baseline, review) == before


@pytest.mark.parametrize(
    "fault",
    [
        "absent",
        "wrong_citation",
        "different_words",
        "cycle",
        "changed_review",
        "changed_language",
        "other_reason",
    ],
)
def test_cannot_silently_merge_or_override_a_substantive_review(fault: str) -> None:
    baseline, review, canonical, plan = sample()
    if fault == "absent":
        plan.edits.clear()
    elif fault == "wrong_citation":
        canonical["body"]["refs"] = ["fact-b"]
        plan.canonical_sha256 = fingerprint(canonical)
    elif fault == "different_words":
        baseline["units"][1]["reading"] = "另一种体验。"
        baseline = edition(language="zh-CN", units=baseline["units"])
        plan.baseline_sha256 = baseline["edition_sha256"]
    elif fault == "cycle":
        plan.duplicates.append(("body", "copy"))
    elif fault == "changed_review":
        review["final"]["zh-CN"]["decisions"]["copy"]["reason"] = "unsupported"
    elif fault == "changed_language":
        plan.language = "en"
        review["final"]["en"] = review["final"]["zh-CN"]
    else:
        review["final"]["zh-CN"]["decisions"]["copy"]["reason"] = "unsupported"
        plan.final_review_sha256 = fingerprint(review["final"]["zh-CN"])
    with pytest.raises(ValueError):
        repair_edition(baseline, review, canonical, plan)


def test_first_section_return_can_move_only_without_overriding_a_final_vote() -> None:
    baseline, review, canonical, plan = sample()
    edit = plan.edits[0]
    edit.stage, edit.reason, edit.reviewed_id, edit.section = (
        "first",
        "outside_section",
        "body",
        "player_feedback_themes",
    )
    review["first_review"]["decisions"]["body"] = dict(
        action="revise", reason=edit.reason, evidence_ids=["fact-a"]
    )
    plan.first_review_sha256 = fingerprint(review["first_review"])
    final = review["final"]["zh-CN"]
    with pytest.raises(ValueError, match="override"):
        repair_edition(baseline, review, canonical, plan)
    del final["invalid"]["body"]
    plan.final_review_sha256 = fingerprint(final)
    assert (
        repair_edition(baseline, review, canonical, plan)["units"][0]["section"]
        == edit.section
    )


def test_cannot_substitute_baseline_for_rewritten_final() -> None:
    baseline, review, canonical, plan = sample()
    review["rewrites"] = {"body": {"zh-CN": "修改过的译文"}}
    with pytest.raises(ValueError, match="rewritten edition"):
        repair_edition(baseline, review, canonical, plan)


def test_source_language_conflict_is_explicit() -> None:
    with pytest.raises(ValueError, match="disagree"):
        source_label("steam_review_zh_cn", "en", dict(original="原文", reading="原文"))
