"""Bind the single successor to the omitted comment and its surviving edition."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import attribution_finals as prior
from game_market_intel.research_reports.quality_pair import save_feedback_final as scope
from game_market_intel.research_reports.quality_pair.content import Row


@pytest.mark.parametrize(
    "fault", ["", "source", "section", "accepted", "wording", "credit"]
)
def test_only_the_omitted_source_bound_feedback_is_reviewed(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    proposed = "One player could not find their save."
    monkeypatch.setattr(scope, "WORDING", canonical_sha256(proposed))
    source = "My save is missing."
    ref, key = prior.SAVE_REF, scope.KEY
    unit = dict(
        unit_id=key,
        section=scope.SECTION,
        classification="quotation",
        support=[ref],
        contrary=[],
        reader_visible_source_credit="One Steam player",
        original_wording_sha256=canonical_sha256(source),
        draft="Earlier wording",
    )
    evidence = {
        ref: dict(
            stream="steam_reviews",
            kind="player_text",
            language="schinese",
            polarity="negative",
            statement=source,
        )
    }
    votes = {k: {"action": "omit"} for k in prior.SAVES}
    votes[prior.FINDING] = {"action": "accept"}
    locations = {k: {"action": "exclude"} for k in prior.SAVES}
    published = {prior.FINDING: {"source": "an independent review"}}
    selected: Row = {k: {} for k in [prior.FINDING, *prior.SAVES]}
    selected[key] = unit
    if fault == "source":
        evidence[ref]["statement"] = "A different review."
    elif fault == "section":
        unit["section"] = "strengths"
    elif fault == "accepted":
        published[key] = {"source": "already included"}
    elif fault == "wording":
        proposed += " A new interpretation."
    elif fault == "credit":
        unit["reader_visible_source_credit"] = ""
    args = (
        selected,
        evidence,
        {"decisions": votes, "locations": locations},
        published,
        proposed,
    )
    if fault:
        with pytest.raises(ValueError):
            scope.prepare(*args)
        return
    subset, sources, lineage = scope.prepare(*args)
    assert subset == {key: {**unit, "draft": proposed}}
    assert sources == evidence
    assert lineage["old_final"] == 150
    assert lineage["untouched_sha256"] == canonical_sha256(
        {k: v for k, v in votes.items() if k != key}
    )
    assert unit["draft"] == "Earlier wording"


def test_one_candidate_reader_and_one_new_operation() -> None:
    node = scope.FINAL.node
    assert node.ordinal == 154 and scope.PREVIEW == 155
    assert node.operation != scope.PARENT.node.operation
    assert (node.output_cap, node.reserve, node.language) == (16384, 242788000, "zh-TW")
    fields = dict(
        ordinal="154", view="reading", language="zh-TW", confirmation=str(uuid4())
    )
    ReadingCommand.model_validate({**fields, "arm": "candidate"})
    with pytest.raises(ValidationError):
        ReadingCommand.model_validate({**fields, "arm": "baseline"})
    with pytest.raises(ValueError):
        scope.approved_wording("A different wording")
