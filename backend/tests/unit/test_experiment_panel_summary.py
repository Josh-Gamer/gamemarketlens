"""Aggregate only verified measures. Never impute unresolved grades."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    Counts,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_summary import (
    _summary,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Result
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Pair,
    Ruling,
)

if TYPE_CHECKING:
    from test_experiment_assessment import freeze, vote
    from test_experiment_protocol import NOW
    from test_experiment_stream import offers
else:
    from tests.unit.test_experiment_assessment import freeze, vote
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_stream import offers


@pytest.mark.parametrize(
    ("points", "reverse", "status"),
    [(1, False, "delivered"), (2, True, "pending"), (0, True, "unresolved")],
)
def test_arbitration_preserves_denominators_and_reverse_preferences(
    points: int, reverse: bool, status: str
) -> None:
    plan, _ = freeze(offers(), uuid4(), NOW)
    first = vote(plan, "en", "one")
    second = vote(plan, "en", "two", points=1)
    judge = vote(plan, "en", "three", points=points, reverse=reverse)
    ruling = Ruling(
        (first.ballot.key, second.ballot.key), judge, digest("synthetic decision")
    )
    pair = Pair(first, second, ruling, review_pending=reverse)
    counts = Counts(2, 2, 1, 0, 2, 0, 0)
    result = Result(uuid4(), "en", "first_visible", pair, (counts, counts), plan)
    row = _summary(result)
    assert row["grade_or_preference_dispute"] and not row["relationship_dispute"]
    assert row["reverse_preference"] is reverse and row["review_pending"] is reverse
    assert row["status"] == status
    assert row["resolved_scores"] is (status != "unresolved")
    for name, agreement in (("original", 2), ("alternative", 1)):
        side = row[name]
        assert isinstance(side, dict)
        assert side["denominator"] == 4 and side["important"] == 1
        assert side["graded_units"] == 2
        assert side["initial_grade_agreement"] == agreement
        assert side["relations"] == asdict(counts)
        if status == "unresolved":
            for key in ("points", "retained", "dimensions", "errors"):
                assert side[key] is None
        else:
            assert side["points"] == (3 if name == "original" else 2 + points)
            assert side["retained"] == 1 and side["errors"] == {}
            assert side["dimensions"]["fact"] == [2, 2]
