"""Protected HTTP replay/status use the authenticated owner and no paid clients."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import httpx
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import DirectMemory
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import ORIGIN, SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_daily_product_usage import attempt
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import DirectMemory
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from tests.unit.test_daily_product_usage import attempt


def test_protected_replay_status_and_cross_account_boundaries(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                owner, csrf = await signed_in(client, provider)
                assert memory.direct is not None
                requests = MagicMock(spec=OwnedProductRequestService)
                completion = MagicMock(spec=OwnedProductCompletionService)
                object.__setattr__(
                    memory.direct.history,
                    "products",
                    BffProductRuntime(requests, completion),
                )
                product = attempt(owner=owner)
                requests.begin.return_value = ProductStart(product, True, None)

                def read(target: UUID, identity: UUID) -> ProductAttempt | None:
                    return (
                        product
                        if target == owner and identity == product.attempt_id
                        else None
                    )

                requests.read.side_effect = read
                headers = {
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Idempotency-Key": str(product.attempt_id),
                }
                path = "/api/v1/research-reports/igdb-game-profile"
                response = await client.post(
                    path, headers=headers, json=selected_request("igdb")
                )
                assert response.status_code == 202
                assert response.json()["data"]["operation"] == "research_product_status"
                bound = requests.begin.call_args.args[0]
                assert bound.owner_user_id == owner
                assert bound.attempt_id == product.attempt_id
                secure(response)
                status_path = "/api/v1/research-products/" + str(product.attempt_id)
                requests.begin.reset_mock()
                response = await client.get(status_path, headers=SAME_ORIGIN)
                assert response.status_code == 202
                assert response.json()["data"]["request_id"] == str(product.attempt_id)
                requests.read.assert_called_once_with(owner, product.attempt_id)
                requests.begin.assert_not_called()
                requests.close_unfinished.assert_not_called()
                completion.finish.assert_not_called()
                secure(response)
                for bad_id in (
                    "invalid",
                    str(UUID(int=0)),
                    str(product.attempt_id).upper() + "x",
                ):
                    rejected = await client.post(
                        path,
                        headers={**headers, "Idempotency-Key": bad_id},
                        json=selected_request("igdb"),
                    )
                    assert rejected.status_code == 400
                rejected = await client.get(
                    status_path,
                    headers={**SAME_ORIGIN, "Origin": "https://foreign.test"},
                )
                assert rejected.status_code == 403
                requests.read.reset_mock()
                other, _ = await signed_in(client, provider, subject="synthetic-b")
                assert other != owner
                foreign = await client.get(status_path, headers=SAME_ORIGIN)
                absent = await client.get(
                    "/api/v1/research-products/" + str(UUID(int=999)),
                    headers=SAME_ORIGIN,
                )
                assert foreign.status_code == absent.status_code == 404
                assert foreign.json() == absent.json()
                assert not sources.calls and not model.calls and not memory.publications
                requests.begin.assert_not_called()
                requests.close_unfinished.assert_not_called()

    asyncio.run(run())
