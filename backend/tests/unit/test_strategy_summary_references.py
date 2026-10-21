"""Summary isolation, saved partial closure and content-free failure locations."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.strategy_semantic_presentation import (
    SemanticPresentation,
    present_semantic,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    PreparedReview,
    PreparedSynthesis,
)
from game_market_intel.research_reports.strategy_versions import parse_saved

if TYPE_CHECKING:
    from test_strategy_core import NOW
    from test_strategy_semantic_artifact import saved
    from test_strategy_semantic_generation import execute, generate
else:
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_semantic_artifact import saved
    from tests.unit.test_strategy_semantic_generation import execute, generate


def test_missing_summary_keeps_exact_two_calls_and_reviewed_partial_result() -> None:
    client, transport, ledger, _ = execute("missing_summary")
    result = generate(client)
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880 and len(transport.requests) == 2
    reviewed = json.loads(transport.requests[1]["input"])["draft"]
    assert [row["finding_id"] for row in reviewed["findings"]] == [
        "finding-0",
        "finding-1",
    ]
    assert reviewed["executive_finding_ids"] == ["finding-0", "finding-1"]
    assert reviewed["excluded"] == ["missing-feedback"]
    reopened = parse_saved(result.model_dump_json().encode())
    assert reopened == result and result.artifact.partial
    assert len(result.artifact.accepted) == len(result.artifact.executive) == 2
    reader = present_semantic(result, now=NOW)
    assert reader.partial and reader.excluded_findings == 0
    assert len(reader.findings) == 2
    assert SemanticPresentation.model_validate_json(reader.model_dump_json()) == reader


@pytest.mark.parametrize("bad_finding", [False, True])
def test_saved_summary_audit_survives_reopen_without_inflating_rejected_count(
    bad_finding: bool,
) -> None:
    result = saved(bad_summary=True, bad_synthesis=bad_finding)
    assert parse_saved(result.model_dump_json().encode()) == result
    reader = present_semantic(result, now=NOW)
    assert reader.partial and reader.excluded_findings == int(bad_finding)
    assert len(reader.findings) == 2 - int(bad_finding)
    assert "missing-feedback" not in reader.executive_finding_ids
    assert not any(
        row.finding.finding_id == "missing-feedback" for row in reader.findings
    )


@pytest.mark.parametrize("mutation", ["alias", "digest", "too_many", "review"])
def test_summary_exclusion_cannot_relabel_existing_findings_or_review_failures(
    mutation: str,
) -> None:
    artifact = saved(bad_summary=True).artifact
    data = artifact.synthesis.model_dump(mode="json")
    if mutation == "alias":
        data["excluded"][0]["unit_id"] = "finding-0"
    elif mutation == "digest":
        data["excluded"][0]["input_sha256"] = "0" * 64
    elif mutation == "too_many":
        data["executive_finding_ids"].append("finding-0")
    else:
        review = artifact.review.model_dump(mode="json")
        review["excluded"] = data["excluded"]
        with pytest.raises(ValueError, match="partition"):
            PreparedReview.model_validate_json(json.dumps(review))
        return
    with pytest.raises(ValueError, match="partition"):
        PreparedSynthesis.model_validate_json(json.dumps(data))


def test_strategy_hard_failure_keeps_safe_locations_through_context() -> None:
    from game_market_intel.sources.failure_diagnostics import source_failure_trace

    client, transport, ledger, _ = execute("unknown_source")
    private = "PRIVATE_MODEL_TEXT_SQL_COOKIE"
    try:
        try:
            generate(client)
        except ValueError:
            raise RuntimeError(private) from None
    except RuntimeError as error:
        assert error.__suppress_context__
        locations = source_failure_trace(error)
    else:
        raise AssertionError("Unknown evidence must remain a hard stop.")
    assert locations[-1][0] == "research_reports.strategy_semantic_units"
    assert all(isinstance(line, int) and line > 0 for _, line in locations)
    assert private not in json.dumps(locations)
    assert len(locations) <= 12 and len(transport.requests) == 1
    # The operation owner, not this generator, closes the unstarted reservation.
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}
