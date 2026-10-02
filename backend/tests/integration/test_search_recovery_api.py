"""Search recovery errors remain specific, actionable and safe over real HTTP."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.joint_contract import JointStop, StopReason

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import PATHS, DirectMemory, direct_client
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import (
        PATHS,
        DirectMemory,
        direct_client,
    )
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )


@pytest.mark.parametrize(
    ("reason", "status", "code"),
    [
        ("dispatch_unknown", 503, "search_recovery_required"),
        ("identity_conflict", 409, "source_identity_mismatch"),
        ("identity_admission", 503, "service_unavailable"),
    ],
)
def test_search_classifies_uncertainty_without_retry_or_report(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    reason: StopReason,
    status: int,
    code: str,
) -> None:
    calls: list[UUID] = []

    async def uncertain(
        self: BffDirectResearchRuntime,
        owner: UUID,
        request: GameIdentityMatchResolveRequest,
    ) -> TrialSearchData:
        calls.append(owner)
        raise JointStop(reason)

    monkeypatch.setattr(BffDirectResearchRuntime, "search", uncertain)

    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            response = await client.post(
                PATHS["search"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json={"game_name": "Clockwork Orchard"},
            )
        assert response.status_code == status
        secure(response)
        body = response.json()
        assert body["data"] is None
        assert body["warnings"] == []
        assert len(body["errors"]) == 1
        error = body["errors"][0]
        assert set(error) == {"code", "message"}
        assert error["code"] == code
        if reason == "dispatch_unknown":
            assert error["message"] == (
                "A source request did not finish safely. Game search requires "
                "operator recovery; repeated searches will not resolve this. "
                "Share the diagnostic ID with the site operator."
            )
        assert "dispatch_unknown" not in response.text
        assert calls == [owner]
        assert sources.calls == []
        assert model.calls == []
        assert memory.publications == []

    asyncio.run(run())


def test_report_uncertainty_is_not_mislabelled_as_search_recovery() -> None:
    import json

    response = _service_failure(JointStop("dispatch_unknown"), operation="igdb")
    body = json.loads(bytes(response.body))
    assert response.status_code == 503
    assert body["errors"][0]["code"] == "service_unavailable"
