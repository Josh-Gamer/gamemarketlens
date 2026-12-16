"""Semantic read projection preserves closure, privacy and current custody."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_semantic_presentation import (
    SemanticPresentation,
    present_semantic,
)

if TYPE_CHECKING:
    from test_strategy_core import NOW
    from test_strategy_semantic_artifact import saved
else:
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_semantic_artifact import saved


@pytest.mark.parametrize(
    ("bad_synthesis", "bad_review", "remaining"),
    [(False, False, 2), (True, False, 1), (False, True, 1), (True, True, 0)],
)
def test_reader_keeps_independent_units_and_accurate_partial_status(
    bad_synthesis: bool, bad_review: bool, remaining: int
) -> None:
    value = saved(bad_synthesis=bad_synthesis, bad_review=bad_review)
    reader = present_semantic(value, now=NOW)
    assert reader.version == "strategy-reader-v4"
    assert sum(row.kind == "finding" for row in reader.exclusions) == 2 - remaining
    assert len(reader.findings) == remaining
    assert reader.partial is (remaining != 2)
    assert reader.excluded_findings == 2 - remaining
    assert set(reader.executive_finding_ids) == {
        row.finding.finding_id for row in reader.findings
    }
    assert reader.figures == value.figures
    assert not reader.history_figures and reader.discovery is None
    assert SemanticPresentation.model_validate_json(reader.model_dump_json()) == reader
    document = json.loads(reader.model_dump_json())
    for row in document["findings"]:
        for field in ("text", "rationale", "limitations"):
            assert set(row["finding"][field]) == {"en", "zh_cn", "zh_tw"}
        assert set(row["review"]["reason"]) == {"en", "zh_cn", "zh_tw"}
    assert "[[N:" not in reader.model_dump_json()
    assert "Invalid 999" not in reader.model_dump_json()
    assert "provider_output_sha256" not in reader.model_dump_json()


def test_competitive_reader_keeps_calendar_order_history_and_exact_evidence() -> None:
    value = saved(competition=True)
    before = value.model_dump_json()
    reader = present_semantic(value, now=NOW)
    assert value.model_dump_json() == before
    assert not reader.partial
    assert reader.history_figures == value.history_figures
    text = reader.findings[0].finding.text
    assert "observations: 4" in text.en
    assert "观测数: 4" in text.zh_cn and "2026年" not in text.zh_cn
    context = reader.findings[0].numeric_context
    assert len(context) == 1  # The repeated rationale does not duplicate the note.
    full = context[0].wording
    assert "2026年" in full.zh_cn and "观测数 4" in full.zh_cn
    assert full.zh_cn.index("2026年") < full.zh_cn.index("观测数 4")
    assert "events, not daily availability" in full.en
    assert len(text.en) < len(full.en)
    fact = value.artifact.synthesis.findings[0].text.numeric_facts.facts[0]
    assert context[0].reference == fact.reference
    assert context[0].evidence_id == fact.evidence_id
    assert full.en == fact.read("en")
    assert isinstance(value.artifact.bundle, CompetitionBundle)
    assert reader.scope == value.artifact.bundle.scope_for("reader")
    available = {row.evidence_id for row in reader.evidence}
    assert {row.evidence_id for row in reader.history_figures} <= available
    assert all(row.web_allowed and row.pdf_allowed for row in reader.evidence)
    for row in reader.findings:
        assert row.confidence == "limited"
        assert set(row.review.checked_evidence_ids) == set(
            (*row.finding.supports, *row.finding.counterevidence)
        )


def test_read_projection_revalidates_saved_objects_and_current_custody() -> None:
    value = saved(competition=True)
    forged = value.model_copy(update={"history_figures": ()})
    with pytest.raises(ValueError, match="fingerprint"):
        present_semantic(forged, now=NOW)
    with pytest.raises(ValueError, match="retention"):
        present_semantic(value, now=NOW + timedelta(days=1))
    with pytest.raises(ValueError, match="future"):
        present_semantic(value, now=NOW - timedelta(seconds=1))


def test_frontend_fixture_matches_validated_saved_projection() -> None:
    from pathlib import Path

    fixture = (
        Path(__file__).resolve().parents[3]
        / "frontend"
        / "src"
        / "test"
        / "semantic-reader.json"
    )
    expected = {
        name: present_semantic(saved(reader_v3=True, **options), now=NOW).model_dump(
            mode="json"
        )
        for name, options in {
            "complete": {"competition": True},
            "partial": {"bad_review": True},
            "no_findings": {"competition": True, "bad_review": True},
        }.items()
    }
    legacy = json.loads(fixture.read_text(encoding="utf-8"))
    exclusions = json.loads(
        fixture.with_name("semantic-reader-exclusions.json").read_text(encoding="utf-8")
    )
    assert exclusions == {
        name: current["exclusions"] for name, current in expected.items()
    }
    for name, current in expected.items():
        assert current["version"] == "strategy-reader-v4"
        omissions = current.pop("exclusions")
        finding_omissions = sum(row["kind"] == "finding" for row in omissions)
        assert finding_omissions == current["excluded_findings"]
        # The archived v3 fixture keeps exercising old-client compatibility.
        # All prior evidence, accepted wording, hashes and counts remain exact.
        current["version"] = "strategy-reader-v3"
        assert legacy[name] == current
