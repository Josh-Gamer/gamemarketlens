"""Only code-owned reasons and locations may cross the diagnostic boundary."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.igdb import IgdbIdentityAdapter, IgdbProjectionError
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.research_reports.joint_contract import JointStop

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
        ("release", "release", "experiment_target"),
        ("projection", "identity_response_invalid", "identity.service"),
    ],
)
def test_identity_failure_boundaries(
    monkeypatch: pytest.MonkeyPatch, fault: str, message: str, component: str
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    provider.ambiguous = fault == "ambiguous"
    original = IgdbIdentityAdapter.project_candidates

    def project(*args: Any, **kwargs: Any) -> tuple[IdentityCandidate, ...]:
        if fault == "projection":
            raise IgdbProjectionError("external_games")
        items = original(*args, **kwargs)
        changes: dict[str, dict[str, object]] = {
            "missing": {"external_ids": ()},
            "platform": {"platforms": ()},
            "title": {"canonical_title": "sentinel"},
            "release": {"entity_status": "unknown"},
        }
        update = changes.get(fault, {})
        return tuple(item.model_copy(update=update) for item in items)

    monkeypatch.setattr(IgdbIdentityAdapter, "project_candidates", project)
    with pytest.raises((ValueError, IdentityServiceError), match=message) as raised:
        asyncio.run(run.root(guard.scope.lookup, ()))
    receipt = observe(raised.value)
    assert any(component in label for label, _ in receipt["locations"])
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
