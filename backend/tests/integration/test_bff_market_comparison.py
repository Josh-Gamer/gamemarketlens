"""Explicit library comparisons use ordinary session, CSRF and owner boundaries."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        OTHER,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        OTHER,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


class ComparisonMemory(ReportMemory):
    def __init__(self) -> None:
        super().__init__()
        self.allowed: set[tuple[UUID, str]] = set()
        self.reads: list[tuple[UUID, str]] = []
        self.expire_after_read = False
        self.model = Mock(side_effect=AssertionError("A comparison called a model."))

    async def build(
        self, transport: ProtocolTransport, **changes: Any
    ) -> BffReportHistoryRuntime:
        store = self

        class SavedPrices(OwnedStrategyService):
            def read(
                self, owner: UUID, report_id: str, *, run_id: UUID | None = None
            ) -> StrategyView:
                assert run_id is None
                store.reads.append((owner, report_id))
                if (owner, report_id) not in store.allowed:
                    raise PersistenceNotFoundError()
                if store.expire_after_read and len(store.reads) == 4:
                    store.now += timedelta(days=9)
                return StrategyView(b"saved original", None, None, None)

        service = SavedPrices(Mock(), clock=lambda: self.now)
        return await super().build(
            transport, strategy=BffStrategyRuntime(service, self.model), **changes
        )


@pytest.mark.parametrize("scope", ["prices", "price_chart"])
@pytest.mark.parametrize("expire", [False, True])
def test_normal_saved_read_rechecks_authority_before_release(
    key: rsa.RSAPrivateKey, scope: str, expire: bool
) -> None:
    async def run() -> None:
        memory = ComparisonMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            ids = [(owner, REPORT), (owner, OTHER)]
            memory.allowed.update(ids)
            memory.expire_after_read = expire
            path = BASE + "/" + REPORT + "/market-comparison"
            body = {"update_id": OTHER, "scope": scope}
            response = await client.post(
                path, json=body, headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            )
            assert memory.reads == ids * 2
            secure(response)
            if expire:
                assert response.status_code == 401
                assert not response.json().get("data")
            else:
                assert response.status_code == 200
                assert response.json()["data"] == {
                    **body,
                    "baseline_id": REPORT,
                    "state": "missing_analysis",
                    "comparison": None,
                }
                if scope == "prices":
                    headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
                    for payload, status in (
                        ({"action": "preview", **body}, 200),
                        ({"action": "versions"}, 200),
                        ({"action": "price_refresh_status", "scope": "chart"}, 200),
                        (
                            {
                                "action": "price_refresh_status",
                                "scope": "chart",
                                "library": "versions",
                            },
                            200,
                        ),
                        ({"action": "price_refresh_start", "scope": "chart"}, 409),
                        (
                            {
                                "action": "price_refresh_open",
                                "scope": "analysis",
                                "operation": "31729e22-af0d-4991-bb0b-b5407267d7a7",
                            },
                            409,
                        ),
                        ({"action": "reopen", "version_sha256": "a" * 64}, 409),
                        ({"action": "save", **body, "version_sha256": "a" * 64}, 409),
                    ):
                        refused = await client.post(
                            path, headers=SAME_ORIGIN, json=payload
                        )
                        assert refused.status_code == 403
                        reply = await client.post(path, headers=headers, json=payload)
                        secure(reply)
                        assert reply.status_code == status
                        if status == 409:
                            assert reply.json()["errors"] == [
                                {"code": "market_version_unavailable"}
                            ]
                        elif payload["action"] == "price_refresh_status":
                            assert reply.json()["data"] == {"refresh": None}
                        elif payload.get("action") == "versions":
                            assert reply.json()["data"] == {
                                "available": False,
                                "versions": [],
                                "next_after": None,
                            }
                        else:
                            assert reply.json()["data"]["version_sha256"] is None
            memory.model.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("scope", ["prices", "price_chart"])
def test_selection_is_closed_and_one_foreign_input_withholds_the_result(
    scope: str,
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ComparisonMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.allowed.update(((owner, REPORT), (UUID(int=987654), OTHER)))
            path = BASE + "/" + REPORT + "/market-comparison"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            body = {"scope": scope, "update_id": OTHER}
            for wrong in (
                {"scope": "prices", "update_id": REPORT},
                {"scope": "new_research", "update_id": OTHER},
                {**body, "owner": str(owner)},
                {"scope": "events"},
            ):
                assert (
                    await client.post(path, headers=headers, json=wrong)
                ).status_code == 400
            assert (
                await client.post(path, headers=SAME_ORIGIN, json=body)
            ).status_code == 403
            assert (
                await client.post(path + "?refresh=1", headers=headers, json=body)
            ).status_code == 400
            assert not memory.reads
            response = await client.post(path, headers=headers, json=body)
            assert response.status_code == 404
            assert response.json()["errors"] == [{"code": "report_not_found"}]
            assert memory.reads == [(owner, REPORT), (owner, OTHER)]
            secure(response)
            memory.model.assert_not_called()

    asyncio.run(run())
