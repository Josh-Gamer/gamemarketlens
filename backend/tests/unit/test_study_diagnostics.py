"""Only code-owned reasons and locations may cross the diagnostic boundary."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.igdb import IgdbProjectionError
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ScreenedIdentity,
)

if TYPE_CHECKING:
    from test_experiment_custody import ready
else:
    from tests.unit.test_experiment_custody import ready


def observe(error: Exception) -> dict[str, Any]:
    records: list[str] = []
    BffResearchObservation(records.append).study_failure(error)
    (line,) = records
    for private in ("synthetic", "Orchard", "123456", "sentinel", ".py", "https:"):
        assert private not in line
    record: dict[str, Any] = json.loads(line)
    assert record["event"] == "study_failure"
    assert len(record["locations"]) <= 12
    return record


@pytest.mark.parametrize(
    ("fault", "message", "component"),
    [
        ("missing", "Missing store", "experiment_custody"),
        ("ambiguous", "Ambiguous", "experiment_custody"),
        ("platform", "platform", "experiment_target"),
        ("title", "title", "experiment_target"),
        ("release", "Unconfirmed game release", "experiment_release"),
        ("early", "Invalid provider release evidence", "experiment_release"),
        ("projection", "identity_response_invalid", "identity.service"),
    ],
)
def test_identity_failure_boundaries(
    monkeypatch: pytest.MonkeyPatch, fault: str, message: str, component: str
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    provider.ambiguous = fault == "ambiguous"
    original = ScreenedIdentity.project_candidates
    projections = 0

    def project(*args: Any, **kwargs: Any) -> tuple[IdentityCandidate, ...]:
        nonlocal projections
        projections += 1
        if fault == "projection":
            raise IgdbProjectionError("external_games")
        if fault == "release":
            adapter, rows, request = args
            # Missing overall status alone no longer negates an explicit
            # Windows Full Release. Remove both proofs at the source.
            rows = [
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("game_status", "release_dates")
                }
                for row in rows
            ]
            args = (adapter, rows, request)
        items = original(*args, **kwargs)
        changes: dict[str, dict[str, object]] = {
            "missing": {"external_ids": ()},
            "platform": {"platforms": ()},
            "title": {"canonical_title": "sentinel"},
            "early": {"entity_status": "Early Access"},
        }
        update = changes.get(fault, {})
        return tuple(item.model_copy(update=update) for item in items)

    monkeypatch.setattr(ScreenedIdentity, "project_candidates", project)
    with pytest.raises((ValueError, IdentityServiceError), match=message) as raised:
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert projections == 1
    receipt = observe(raised.value)
    locations = {label for label, line in receipt["locations"] if line > 0}
    assert any(component in label for label in locations)
    if fault in ("release", "early"):
        assert "services.experiment_custody" in locations
    if fault == "projection":
        assert receipt["reason"] == "identity_response_invalid"
        assert receipt["projection"] == "external_games"
    else:
        assert receipt["reason"] == "validation"
        assert receipt["projection"] is None
    assert issued == [1, 2, 3, 4]
    assert provider.revoke == provider.search == 1
    with pytest.raises(JointStop, match="dispatch_unknown"):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert issued == [1, 2, 3, 4]
    assert projections == 1


def test_missing_overall_with_windows_full_remains_eligible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    original = ScreenedIdentity.project_candidates

    def project(*args: Any, **kwargs: Any) -> tuple[IdentityCandidate, ...]:
        adapter, rows, request = args
        without = [{k: v for k, v in row.items() if k != "game_status"} for row in rows]
        return original(adapter, without, request, **kwargs)

    monkeypatch.setattr(ScreenedIdentity, "project_candidates", project)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    item = root.intake.found.candidates[0]
    # The legacy display infers a release. It cannot invent an overall label.
    assert item.entity_status == "released"
    evidence = item.release_context.assessment
    assert evidence and evidence.overall is None and evidence.windows_full == 1
    assert evidence.verdict == "supported" and evidence.source == "igdb"
    assert provider.search == 1
    assert issued == [1, 2, 3, 4, 14, 15, 16, *range(5, 14)]


def test_untrusted_errors_and_failed_sink() -> None:
    private = "https://sentinel.invalid/token"
    error = IdentityServiceError("identity_response_invalid", private, 502)
    try:
        raise error from IgdbProjectionError(private)
    except IdentityServiceError as caught:
        assert observe(caught)["projection"] == "projection"
    assert observe(JointStop("source_permission"))["reason"] == "source_permission"
    nested = RuntimeError(private)
    nested.__cause__ = nested
    assert observe(nested)["reason"] == "unknown"

    def unavailable(line: str) -> None:
        raise OSError(private)

    BffResearchObservation(unavailable).study_failure(nested)
