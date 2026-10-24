"""Bounded collection decisions, retained exclusions and partial-source behavior."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.itad_prices import ItadSourceError

if TYPE_CHECKING:
    from test_competition_bundle import bundle, retained
    from test_competition_transport import Ledger, plan
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_bundle import bundle, retained
    from tests.unit.test_competition_transport import Ledger, plan
    from tests.unit.test_strategy_core import NOW


class Run(Ledger):
    closed = False

    async def close(self) -> None:
        await self.release_reserved()
        self.closed = True

    async def require_known(self) -> None:
        if collection_unresolved(tuple(self.rows.values())):
            raise ResearchCostUncertain()

    async def release_reserved(self) -> None:
        for key, row in self.rows.items():
            if row.state == "reserved":
                self.rows[key] = row.advance("released")


class ProfileFixture(CompetitiveProfileSource):
    def __init__(self, *, excluded: int | None = None) -> None:
        self.called: list[int] = []
        self.excluded = excluded

    async def acquire(
        self,
        current: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedCompetitiveProfile:
        check()
        self.called.append(use.igdb_id)
        for call in current.calls:
            if call.call_id.startswith(f"igdb-{use.igdb_id}-"):
                await accounting.transition(call, "dispatched")
                await accounting.transition(
                    call,
                    "returned",
                    CollectionObservation(
                        status_code=200,
                        received_bytes=0,
                        body_complete=True,
                        elapsed_ms=0,
                    ),
                )
                await accounting.transition(call, "settled")
        result = retained(use.igdb_id)
        if use.igdb_id == self.excluded:
            # A separate valid retained source, not an edited hash-bearing snapshot.
            from game_market_intel.sources.igdb_competitive_profile import (
                IgdbCompetitiveProfileAdapter,
            )

            projected = IgdbCompetitiveProfileAdapter().project(
                [
                    {
                        "id": use.igdb_id,
                        "name": "Original synthetic console-only exclusion",
                        "url": "https://www.igdb.com/games/synthetic-excluded",
                        "platforms": [{"name": "Original synthetic console"}],
                    }
                ],
                use.igdb_id,
                retrieved_at=NOW,
            )
            return RetainedCompetitiveProfile.retain(projected, use)
        return type(result)(
            content=result.content, content_sha256=result.content_sha256, use=use
        )


def setup(
    *, maximum: int = 2, **overrides: Any
) -> tuple[StrategyBundle, CompetitionRequest, CompetitionPlan]:
    base = bundle().base
    first = base.scope.subjects[0]
    request = CompetitionRequest.model_validate_json(
        json.dumps(
            {
                "purpose": base.scope.purpose,
                "platform": "Windows",
                "region": "US",
                "as_of": NOW.isoformat(),
                "history_days": 365,
                "maximum_comparisons": maximum,
                "selections": [
                    {
                        "report_id": first.original_report_id,
                        "original_sha256": first.original_sha256,
                        "role": "target",
                        "selection_reason": "Original synthetic target",
                    }
                ],
                **overrides,
            }
        )
    )
    payload = plan().model_dump(mode="json")
    payload["profiles"] = [
        retained(n).use.model_dump(mode="json") for n in (100, 101, 102, 103)
    ]
    current = CompetitionPlan.model_validate_json(json.dumps(payload))
    return base, request, current


def collect(
    *,
    status: int = 200,
    content: bytes = b"[]",
    maximum: int = 2,
    excluded: int | None = None,
    permissions: bool = True,
    choices: Sequence[dict[str, Any]] = (),
) -> tuple[CompetitionBundle, Run, ProfileFixture, list[httpx.Request]]:
    base, request, current = setup(maximum=maximum, choices=choices)
    if not permissions:
        data = current.model_dump(mode="json")
        data["profiles"][1]["export"] = False
        current = CompetitionPlan.model_validate_json(json.dumps(data))
    run = Run(current)
    profiles = ProfileFixture(excluded=excluded)
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if status == 0:
            raise httpx.ReadTimeout("Original synthetic unknown history.")
        return httpx.Response(
            status, content=content, headers={"Content-Type": "application/json"}
        )

    history = CompetitiveHistorySource(
        SecretStr("original-synthetic-key"),
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    result = asyncio.run(
        collect_competition(
            request,
            base,
            current,
            run,
            profiles=profiles,
            history=history,
            history_subjects={current.histories[0].request.sha256: "subject-0"},
            clock=lambda: NOW,
            check=lambda: None,
            source_gate=SourceAcquisitionGate(scheduler=SourceScheduler()),
            operation=UUID(int=701),
            source_deadline=time.monotonic() + 300,
        )
    )
    return result, run, profiles, calls


def test_selection_is_bounded_and_unused_calls_are_released() -> None:
    result, run, source, calls = collect()
    assert source.called == [100, 101, 102]
    assert len(calls) == 1
    assert [r.role for r in result.decisions] == [
        "experience_reference",
        "experience_reference",
        None,
    ]
    assert len(result.scope.subjects) == 3 and len(result.histories) == 1
    assert all(
        r.state == "released"
        for key, r in run.rows.items()
        if key.startswith("igdb-103-")
    )
    assert all(r.state in {"released", "settled"} for r in run.rows.values())


def test_assessed_exclusion_remains_auditable_without_becoming_a_subject() -> None:
    result, _, source, _ = collect(excluded=101)
    assert source.called == [100, 101, 102, 103]
    assert result.decisions[0].role is None
    assert "comparability remains unproven" in result.decisions[0].reason
    assert [p.content.profile.source_game_id for p in result.profiles] == [
        101,
        102,
        103,
    ]
    assert [s.identity for s in result.scope.subjects] == [
        "IGDB:100",
        "IGDB:102",
        "IGDB:103",
    ]
    assert not any(e.subject_id == "igdb-101" for e in result.evidence)
    assert "synthetic console" not in json.dumps(result.model_input())


def test_permissions_do_not_supply_automatic_comparability() -> None:
    result, _, source, _ = collect(permissions=False)
    assert source.called == [100, 101, 102, 103]
    assert result.decisions[0].role is None
    assert "permissions are unavailable" in result.decisions[0].reason
    assert len(result.scope.subjects) == 3


@pytest.mark.parametrize("status", [400, 404, 429, 503])
def test_known_history_unavailability_preserves_other_evidence(status: int) -> None:
    result, run, _, calls = collect(status=status)
    assert result.histories == () and len(result.scope.subjects) == 3
    assert any("price history was not collected" in s for s in result.limitations)
    assert run.rows["history-0"].state == "settled"
    assert run.rows["history-0"].spent_usd_nano == 0
    assert result.base == setup()[0] and result.evidence
    assert len(result.profiles) == 2
    assert all(row.state in {"settled", "released"} for row in run.rows.values())
    if status == 400:
        assert any("itad_request_rejected" in row for row in result.limitations)
    assert len(calls) == 1


@pytest.mark.parametrize("content", [b"not-json", b'{"error": "invalid history"}'])
def test_invalid_history_preserves_independent_evidence(content: bytes) -> None:
    result, run, profiles, calls = collect(content=content)
    assert result.histories == ()
    assert result.base == setup()[0] and result.evidence
    assert len(result.profiles) == 2 and profiles.called == [100, 101, 102]
    assert len(calls) == 1 and not run.closed
    assert any("itad_response_invalid" in row for row in result.limitations)
    receipt = run.rows["history-0"]
    assert receipt.state == "settled" and receipt.spent_usd_nano == 0
    assert receipt.observation is not None
    assert receipt.observation.status_code == 200
    assert receipt.observation.body_complete is True


@pytest.mark.parametrize("status", [401, 403])
def test_permission_failure_cannot_publish_partial_success(status: int) -> None:
    with pytest.raises(ItadSourceError):
        collect(status=status)


def test_unknown_history_outcome_does_not_continue_to_model() -> None:
    with pytest.raises(ResearchCostUncertain):
        collect(status=0)


def test_explicit_exclusion_needs_no_candidate_fetch() -> None:
    result, _, source, _ = collect(
        choices=[
            {"igdb_id": 101, "role": None, "reason": "Outside the user's scope"},
            {
                "igdb_id": 102,
                "role": "commercial_reference",
                "reason": "Explicit bounded commercial reference, not causal proof",
            },
        ]
    )
    assert source.called == [100, 102]
    assert result.decisions[0].reason == "Outside the user's scope"
    assert result.scope.subjects[1].role == "commercial_reference"


def test_zero_comparison_request_keeps_discovery_without_candidate_fetch() -> None:
    result, _, source, _ = collect(maximum=0)
    assert source.called == [100]
    assert len(result.scope.subjects) == 1 and result.profiles == ()
