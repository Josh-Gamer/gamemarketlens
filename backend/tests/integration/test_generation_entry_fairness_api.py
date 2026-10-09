"""Authenticated root entry fairness and replay before the shared rate gate."""

from __future__ import annotations

import asyncio
import json
from contextlib import ExitStack
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_product_runtime import (
    BffProductRuntime,
    product_request_context,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import PATHS, DirectMemory, direct_client
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_daily_product_usage import attempt, successful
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
        selected_request,
    )
    from tests.unit.test_daily_product_usage import attempt, successful


def test_failed_owner_cannot_exhaust_another_owners_entry_and_save(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            first, csrf = await signed_in(client, provider)
            assert memory.direct is not None
            gate = memory.direct.admission
            gate._clock = lambda: 100.0
            sources.wikidata_unavailable = True
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            for _ in range(3):
                failed = await client.post(
                    PATHS["wikidata"],
                    headers=headers,
                    json=selected_request("wikidata"),
                )
                assert failed.status_code == 503
            calls = list(sources.calls)
            for _ in range(8):
                refused = await client.post(
                    PATHS["wikidata"],
                    headers=headers,
                    json=selected_request("wikidata"),
                )
                assert refused.status_code == 429
                assert refused.json()["errors"][0]["code"] == (
                    "research_entry_account_rate_limited"
                )
                secure(refused)
            assert sources.calls == calls and not model.calls
            assert len(gate._buckets["generation"]) == 3
            second, csrf = await signed_in(client, provider, "synthetic-b")
            assert second != first
            sources.wikidata_unavailable = False
            saved = await client.post(
                PATHS["igdb"],
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json=selected_request("igdb"),
            )
            assert saved.status_code == 200, saved.text
            report_id = saved.json()["data"]["history_capture"]["report_id"]
            reopened = await client.get(
                f"/api/v1/reports/{report_id}", headers=SAME_ORIGIN
            )
            assert reopened.status_code == 200
            secure(reopened)
            assert len(gate._buckets["generation"]) == 4
            assert len(model.calls) == 2
            assert not gate._generation_owners
            assert (second, report_id) in memory.saved
            assert (first, report_id) not in memory.saved

    asyncio.run(run())


@pytest.mark.parametrize("closed", [False, True])
@pytest.mark.parametrize("entry_state", ["busy", "rate"])
def test_root_replay_precedes_account_gate_without_dispatch(
    key: rsa.RSAPrivateKey, closed: bool, entry_state: str
) -> None:
    async def run() -> None:
        memory = DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            assert memory.direct is not None
            requests = MagicMock(spec=OwnedProductRequestService)
            completion = MagicMock(spec=OwnedProductCompletionService)
            object.__setattr__(
                memory.direct.history,
                "products",
                BffProductRuntime(requests, completion),
            )
            body = selected_request("igdb")
            product = attempt(owner=owner)
            context = product_request_context(
                owner,
                product.attempt_id,
                "igdb",
                validate_json_body(json.dumps(body).encode(), "igdb"),
            )
            product = product.model_copy(
                update={"request_sha256": context.request_sha256}
            )
            if closed:
                product = successful(product)
            requests.begin.return_value = ProductStart(product, True, None)
            gate = memory.direct.admission
            gate._clock = lambda: 100.0
            for _ in range(2 if entry_state == "busy" else 3):
                with gate.admit("generation", owner=owner):
                    pass
            with ExitStack() as active:
                if entry_state == "busy":
                    active.enter_context(gate.admit("generation", owner=owner))
                response = await client.post(
                    PATHS["igdb"],
                    headers={
                        **SAME_ORIGIN,
                        "X-GMI-CSRF": csrf,
                        "Idempotency-Key": str(product.attempt_id),
                    },
                    json=body,
                )
                assert len(gate._buckets["generation"]) == 3
            assert response.status_code == (200 if closed else 202), response.text
            assert response.json()["data"]["request_id"] == str(product.attempt_id)
            assert response.json()["data"]["state"] == (
                "completed" if closed else "running"
            )
            secure(response)
            requests.begin.assert_called_once()
            assert requests.begin.call_args.args[0] == context
            requests.close_unfinished.assert_not_called()
            completion.finish.assert_not_called()
            assert not gate._generation_owners
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
