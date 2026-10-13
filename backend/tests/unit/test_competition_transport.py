"""Offline transport and uncertainty checks; no claim of database acceptance."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError

if TYPE_CHECKING:
    from test_competition_bundle import bundle, retained
    from test_igdb_competitive_profile import TARGET, profile
    from test_strategy_core import NOW
    from test_strategy_provider import OWNER
    from test_strategy_provider import plan as model_plan
else:
    from tests.unit.test_competition_bundle import bundle, retained
    from tests.unit.test_igdb_competitive_profile import TARGET, profile
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import OWNER
    from tests.unit.test_strategy_provider import plan as model_plan


def plan() -> CompetitionPlan:
    history = bundle().histories[0].snapshot
    return CompetitionPlan(
        model_plan=model_plan(),
        collection_authorization_reference="new-original-synthetic-collection",
        source_charge="explicitly-included-no-incremental-charge",
        profiles=(retained(TARGET).use,),
        histories=(PlannedHistory(request=history.request, use=history.use),),
    )


class Ledger:
    def __init__(
        self,
        current: CompetitionPlan,
        *,
        fail: tuple[str, CollectionState] | None = None,
        cancel: bool = False,
    ) -> None:
        self.rows = {
            call.call_id: CollectionReceipt(call=call) for call in current.calls
        }
        self.events: list[tuple[str, CollectionState]] = []
        self.fail, self.cancel = fail, cancel

    def require_dispatch(self, call: CollectionCall) -> None:
        assert call == self.rows[call.call_id].call

    async def transition(
        self,
        call: CollectionCall,
        state: CollectionState,
        observation: CollectionObservation | None = None,
    ) -> None:
        event = (call.stage, state)
        self.events.append(event)
        assert call == self.rows[call.call_id].call
        if event == self.fail:
            if self.cancel:
                raise asyncio.CancelledError()
            raise RuntimeError("Original synthetic receipt-write fault.")
        self.rows[call.call_id] = self.rows[call.call_id].advance(
            state, observation=observation
        )


class Upstream:
    def __init__(self, ledger: Ledger, *, failure: str | None = None) -> None:
        self.ledger, self.failure = ledger, failure
        self.stages: list[str] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        stage = request.url.path.rsplit("/", 1)[-1]
        self.stages.append(stage)
        assert (stage, "dispatched") in self.ledger.events
        if self.failure == stage:
            raise httpx.ReadTimeout("Synthetic unknown response.")
        if stage == "token":
            return httpx.Response(
                200,
                json={
                    "access_token": "original-synthetic-token",
                    "expires_in": 3600,
                    "token_type": "bearer",
                },
            )
        if stage == "validate":
            return httpx.Response(
                200,
                json={
                    "client_id": "synthetic-client",
                    "scopes": [],
                    "expires_in": 3500,
                },
            )
        if stage == "games":
            return httpx.Response(200, json=[profile()])
        assert stage == "revoke"
        return httpx.Response(200, content=b"")


def source(upstream: Upstream) -> CompetitiveProfileSource:
    return CompetitiveProfileSource(
        IdentityCredentials("synthetic-client", "synthetic-secret"),
        transport=httpx.MockTransport(upstream.handle),
        utc_clock=lambda: NOW,
    )


def test_exact_plan_includes_each_auth_cleanup_and_history_request() -> None:
    current = plan()
    current.require_current(OWNER, NOW)
    assert current.source_calls == 5
    assert current.source_response_bytes == 1_590_272
    assert current.reservation_usd_nano == model_plan().reservation_usd_nano
    assert CompetitionPlan.model_validate_json(current.model_dump_json()) == current
    assert current.calls[0].request_sha256 == current.calls[3].request_sha256
    with pytest.raises(ValueError):
        current.require_current(UUID(int=999), NOW)
    with pytest.raises(ValueError):
        current.require_current(OWNER, NOW + timedelta(hours=2))


@pytest.mark.parametrize(
    "change",
    [
        {"source_retries": 1},
        {"source_concurrency": 2},
        {"source_charge": "assumed-free"},
        {"deadline_seconds": 301},
        {"profiles": [], "histories": []},
    ],
)
def test_unknown_or_unbounded_authority_rejected(change: dict[str, Any]) -> None:
    payload = plan().model_dump(mode="json")
    payload.update(change)
    with pytest.raises(ValidationError):
        CompetitionPlan.model_validate_json(json.dumps(payload))


def test_profile_has_four_separate_dispatch_return_and_settlement_receipts() -> None:
    current = plan()
    ledger = Ledger(current)
    upstream = Upstream(ledger)
    result = asyncio.run(
        source(upstream).acquire(
            current, current.profiles[0], ledger, check=lambda: None
        )
    )
    assert result.content.profile.source_game_id == TARGET
    assert len(result.content.candidates) == 2
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    for stage in upstream.stages:
        row = ledger.rows[f"igdb-{TARGET}-{stage}"]
        assert row.state == "settled" and row.spent_usd_nano == 0
        assert row.observation is not None and row.observation.body_complete
        assert row.observation.status_code == 200
        assert 0 <= row.observation.received_bytes <= row.call.response_bytes
        serialized = row.model_dump_json()
        assert "original-synthetic-token" not in serialized
        assert "synthetic-secret" not in serialized
        assert "https://" not in serialized
        assert (
            ledger.events.index((stage, "dispatched"))
            < ledger.events.index((stage, "returned"))
            < ledger.events.index((stage, "settled"))
        )
    assert ledger.rows["history-0"].state == "reserved"


@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_unknown_network_effect_is_not_settled_or_replayed(stage: str) -> None:
    current = plan()
    ledger = Ledger(current)
    upstream = Upstream(ledger, failure=stage)
    service = source(upstream)
    with pytest.raises(IgdbGameProfileSourceError):
        asyncio.run(
            service.acquire(current, current.profiles[0], ledger, check=lambda: None)
        )
    row = ledger.rows[f"igdb-{TARGET}-{stage}"]
    assert row.state == "dispatched" and row.spent_usd_nano is None
    assert upstream.stages.count(stage) == 1
    if stage != "token":
        assert upstream.stages[-1] == "revoke"
    before = list(upstream.stages)
    # A new independently reserved run is allowed after verified cleanup.
    # Unknown issuance/revocation remains latched across run objects.
    fresh = Ledger(current)
    upstream.ledger, upstream.failure = fresh, None
    if stage in {"token", "revoke"}:
        with pytest.raises(IgdbGameProfileSourceError) as blocked:
            asyncio.run(
                service.acquire(current, current.profiles[0], fresh, check=lambda: None)
            )
        assert blocked.value.category == "identity_cleanup_uncertain"
        assert upstream.stages == before
    else:
        result = asyncio.run(
            service.acquire(current, current.profiles[0], fresh, check=lambda: None)
        )
        assert result.content.profile.source_game_id == TARGET
        assert upstream.stages == before + ["token", "validate", "games", "revoke"]
        assert row.state == "dispatched" and row.spent_usd_nano is None


@pytest.mark.parametrize("state", ["returned", "settled"])
@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_receipt_fault_preserves_cleanup_and_prevents_publication(
    stage: str, state: CollectionState
) -> None:
    current = plan()
    ledger = Ledger(current, fail=(stage, state))
    upstream = Upstream(ledger)
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(
            source(upstream).acquire(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages[-1] == "revoke"
    assert len(set(upstream.stages)) == len(upstream.stages)
    assert ledger.rows[f"igdb-{TARGET}-{stage}"].spent_usd_nano is None
    if stage == "token":
        assert upstream.stages == ["token", "revoke"]


@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_cancel_during_response_receipt_still_revokes_known_token(stage: str) -> None:
    current = plan()
    ledger = Ledger(current, fail=(stage, "returned"), cancel=True)
    upstream = Upstream(ledger)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            source(upstream).acquire(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages[-1] == "revoke"
    assert upstream.stages.count("revoke") == 1
    assert ledger.rows[f"igdb-{TARGET}-{stage}"].state == "dispatched"


def test_cleanup_receipt_failure_does_not_prevent_reserved_revoke() -> None:
    current = plan()
    ledger = Ledger(current, fail=("revoke", "dispatched"))
    upstream = Upstream(ledger)
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(
            source(upstream).acquire(
                current, current.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    assert ledger.rows[f"igdb-{TARGET}-revoke"].state == "reserved"


def test_no_synthetic_transport_fallback_or_new_token_after_admission_failure() -> None:
    current = plan()
    ledger = Ledger(current)
    service = CompetitiveProfileSource(
        IdentityCredentials("synthetic-client", "synthetic-secret"),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(
            service.acquire(current, current.profiles[0], ledger, check=lambda: None)
        )
    assert ledger.events == []
