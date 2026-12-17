"""Bounded private preparation verifies both directions of a Steam edition edge."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api import bff_trial_runtime as runtime_module
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from tools.verification.metadata_research_sources import MetadataTransport

if TYPE_CHECKING:
    import test_research_trial_policy as policy
    import test_steam_edition as edition
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_research_trial_policy as policy
    from tests.unit import test_steam_edition as edition
    from tests.unit.test_research_trial_transport import Admission


class Transport(MetadataTransport):
    def __init__(self, case: str) -> None:
        super().__init__("Clockwork Orchard", 1950, "Q42")
        self.case = case
        self.queries: list[str] = []

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self.queries.append(query)
        if "where bundles = (1951)" in query:
            if self.case == "provider":
                return IdentityHttpResponse(403, "application/json", "2", b"{}")
            if self.case == "invalid":
                return self.response({})
            base = {
                "id": 1950,
                "name": self.title,
                "game_type": {"type": "Remake"},
                "bundles": [1951],
            }
            addon: dict[str, Any] = {
                "id": 1952,
                "name": "Its episode",
                "game_type": {"type": "DLC Addon"},
                "parent_game": {"id": 1950, "name": self.title},
                "bundles": [1951],
            }
            if self.case == "multigame":
                addon["game_type"] = {"type": "Main Game"}
                addon.pop("parent_game")
            if self.case == "foreign":
                addon["parent_game"]["id"] = 999
            return self.response([base, addon])
        row: dict[str, Any] = {
            "id": 1950,
            "name": self.title,
            "slug": "synthetic-quest",
            "game_type": {"type": "Remake"},
            "bundles": [edition.bundle()],
        }
        if self.case == "long":
            row["bundles"][0]["name"] = "x" * 181
        return self.response([row])

    async def revoke_app_token(
        self, client_id: str, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        if self.case == "cleanup" and len(self.queries) == 2:
            return IdentityHttpResponse(500, "application/json", "2", b"{}")
        return await super().revoke_app_token(
            client_id, token, timeout_seconds=timeout_seconds
        )


@pytest.mark.parametrize(
    "case", ["valid", "multigame", "foreign", "provider", "invalid", "long", "cleanup"]
)
def test_prepare_edition_is_generic_bounded_and_preserves_main(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    transport = Transport(case)
    calls = Admission()
    saved: list[JointScope] = []
    window = policy.window().model_copy(
        update={"version": "private-research-v2", "retention_until": None}
    )

    async def discover(
        *args: Any, **kwargs: Any
    ) -> tuple[tuple[()], int, tuple[()], None]:
        return (), 0, (), None

    monkeypatch.setattr(runtime_module, "discover_bindings", discover)
    value = SimpleNamespace(
        require_owner=lambda owner: None,
        reviewed_search=None,
        serial_search=None,
        configuration=ResearchTrialConfiguration(
            version="private-research-v2",
            trial_id=policy.TRIAL,
            owner_user_id=policy.OWNER,
        ),
        admission=SimpleNamespace(
            discovery=calls.discovery,
            window=lambda owner: window,
            permissions=lambda owner: SimpleNamespace(use_versions=(), providers=()),
            revision=lambda owner: 1,
            prepare=lambda owner, scope: saved.append(scope),
            manifest=lambda *args, **kwargs: SimpleNamespace(
                verified_at=policy.NOW, expires_at=policy.NOW + timedelta(hours=1)
            ),
        ),
        keys=SimpleNamespace(
            configured=lambda stream: True,
            igdb=lambda: IdentityCredentials("synthetic-client", "synthetic-secret"),
        ),
        identity_transport=transport,
        resources=object(),
        clock=lambda: policy.NOW,
        monotonic=lambda: 0,
        observation=None,
        source_gate=SourceAcquisitionGate(),
    )
    runtime = cast(BffTrialResearch, value)
    value.identity = lambda owner, **kwargs: BffTrialResearch.identity(
        runtime, owner, **kwargs
    )
    selected = TrialSelection(
        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
    )
    if case == "cleanup":
        with pytest.raises(JointStop, match="dispatch_unknown"):
            asyncio.run(BffTrialResearch.prepare(runtime, policy.OWNER, selected))
        assert saved == []
        return
    result = asyncio.run(BffTrialResearch.prepare(runtime, policy.OWNER, selected))
    assert isinstance(result.selection, SelectedIgdbResearchReportRequest)
    assert result.selection.igdb_id == 1950
    assert result.selection.selected_title == "Clockwork Orchard"
    assert len(saved) == 1
    assert result.fresh_source_requests == (4 if case == "long" else 8)
    assert sum(action == "close" for action, _ in calls.calls) == (
        1 if case == "long" else 2
    )
    assert all(
        not values["failed"] for action, values in calls.calls if action == "close"
    )
    if case == "valid":
        assert result.steam_edition == edition.edition()
        assert result.steam_candidate is not None
        assert result.steam_candidate.title == edition.TITLE
        assert result.steam_candidate.binding.provider_id == "123456"
        assert saved[0].steam_edition == edition.edition()
    else:
        assert result.steam_edition is None
        assert result.steam_candidate is None
        assert result.bound_streams == ("igdb",)
        expected_reason = {
            "provider": "provider_permission",
            "invalid": "invalid_upstream_response",
        }.get(case, "binding_unverified")
        assert all(e.reason == expected_reason for e in result.binding_exclusions)
        assert {e.stream for e in result.binding_exclusions} == {
            "steam_store",
            "steam_reviews",
            "itad",
        }
