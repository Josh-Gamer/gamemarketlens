"""Protected publication refuses private bytes after authorization failure."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import PATHS, DirectMemory, direct_client
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import SAME_ORIGIN, signed_in
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_direct_research_api import (
        PATHS,
        SAME_ORIGIN,
        DirectMemory,
        ProtocolTransport,
        SyntheticModel,
        SyntheticSources,
        direct_client,
        selected_request,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


@pytest.mark.parametrize("failure", ["authorization", "database"])
def test_publication_guard_after_paid_models_has_no_private_fallback(
    key: rsa.RSAPrivateKey,
    failure: str,
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            memory.publication_error = (
                SessionAuthorizationRequired()
                if failure == "authorization"
                else PersistenceOperationError()
            )
            response = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
        assert response.status_code == (401 if failure == "authorization" else 503), (
            response.text
        )
        assert response.json()["data"] is None
        assert not memory.saved and len(memory.publications) == 1
        assert model.calls == ["extraction", "selection"]
        assert model.costs.spent == 880 and model.costs.held == 0
        cookies = response.headers.get_list("set-cookie")
        if failure == "authorization":
            assert cookies and all("Max-Age=0" in value for value in cookies)
        else:
            assert not cookies

    asyncio.run(run())
