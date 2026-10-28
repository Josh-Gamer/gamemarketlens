"""Omission explanations use saved metadata without inventing reviewer wording."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.strategy_reader_exclusions import (
    reader_exclusions,
)

if TYPE_CHECKING:
    from test_strategy_semantic_artifact import saved
else:
    from tests.unit.test_strategy_semantic_artifact import saved


@pytest.mark.parametrize(
    ("bad_synthesis", "bad_review", "expected"),
    [(False, False, 0), (True, False, 1), (False, True, 1), (True, True, 2)],
)
def test_saved_omissions_preserve_exact_count_and_immutable_bytes(
    bad_synthesis: bool, bad_review: bool, expected: int
) -> None:
    value = saved(bad_synthesis=bad_synthesis, bad_review=bad_review)
    before = value.model_dump_json()
    visible = frozenset(row.finding_id for row in value.artifact.accepted)
    notes = reader_exclusions(value.artifact, visible)
    assert len(notes) == expected
    assert sum(row.kind == "finding" for row in notes) == expected
    assert not {row.unit_id for row in notes} & visible
    assert value.model_dump_json() == before
    for note in notes:
        assert "input_sha256" not in note.model_dump()
        assert "Invalid 999" not in note.model_dump_json()
        assert "text" not in note.model_dump()


def test_review_rejection_retains_known_chapter_without_claiming_exact_reason() -> None:
    value = saved(bad_review=True)
    notes = reader_exclusions(
        value.artifact, frozenset(row.finding_id for row in value.artifact.accepted)
    )
    assert len(notes) == 1
    assert notes[0].model_dump() == {
        "kind": "finding",
        "unit_id": "finding-0",
        "section": "pricing_and_promotions",
        "reason": "review_rejected",
    }
    # The exact provider rejection text was never persisted in UnitExclusion.
    assert set(type(notes[0]).model_fields) == {"kind", "unit_id", "section", "reason"}


def test_invalid_synthesis_does_not_invent_a_chapter_from_similar_findings() -> None:
    value = saved(bad_synthesis=True)
    notes = reader_exclusions(value.artifact, frozenset({"finding-1"}))
    assert len(notes) == 1
    assert notes[0].section is None
    assert notes[0].reason == "numeric_wording_invalid"


def test_missing_summary_reference_is_not_an_excluded_finding() -> None:
    value = saved(bad_summary=True)
    notes = reader_exclusions(value.artifact, frozenset({"finding-0", "finding-1"}))
    assert len(notes) == 1
    assert notes[0].kind == "summary"
    assert notes[0].section == "executive_summary"
    assert notes[0].reason == "summary_reference_invalid"
    assert sum(row.kind == "finding" for row in notes) == 0


def test_reader_permission_filter_has_its_own_reason_and_preserves_review() -> None:
    value = saved()
    before = value.model_dump_json()
    notes = reader_exclusions(value.artifact, frozenset({"finding-1"}))
    assert len(notes) == 1
    assert notes[0].reason == "evidence_not_permitted"
    assert notes[0].section == "pricing_and_promotions"
    assert not value.artifact.partial
    assert value.model_dump_json() == before


def test_unaccepted_identity_cannot_be_projected_as_visible() -> None:
    value = saved(bad_review=True)
    with pytest.raises(ValueError, match="independently accepted"):
        reader_exclusions(value.artifact, frozenset({"finding-0", "finding-1"}))
