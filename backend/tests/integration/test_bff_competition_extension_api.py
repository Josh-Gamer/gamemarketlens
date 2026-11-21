"""Real protected HTTP entry; synthetic product/model boundaries, no live IO."""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_owned_competition_product import ProductOwner
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_owned_competition_product import ProductOwner


class CompetitionMemory(ReportMemory):
    def __init__(self) -> None:
        super().__init__()
        self.source = ProductOwner()
        self.requests, self.completion = Mock(), Mock()
        self.competition = Mock(spec=OwnedCompetitionProduct)
        self.competition.execute = AsyncMock(
            return_value=Mock(
                model_receipt=Mock(
                    state="completed", plan=self.source.start.strategy_plan
                )
            )
        )
        self.start = self.source.start
        self.replay = False
        self.requests.begin_extension.side_effect = self.begin
        self.requests.close_unfinished.side_effect = lambda _: (
            self.start.attempt.fail_after_fencing(self.source.clock)
        )

    def begin(self, context: ProductExecutionContext, *_: object) -> object:
        self.start = replace(
            self.source.start,
            replayed=self.replay,
            attempt=self.source.start.attempt.model_copy(
                update={
                    "owner_user_id": context.owner_user_id,
                    "attempt_id": context.attempt_id,
                    "request_sha256": context.request_sha256,
                }
            ),
        )
        return self.start

    async def build(
        self, transport: ProtocolTransport, **changes: Any
    ) -> BffReportHistoryRuntime:
        legacy = Mock(spec=OwnedStrategyService)

        def read(owner: UUID, report: str) -> StrategyView:
            assert self.report_runtime is not None
            original = self.report_runtime.reports.read(owner, report).report_json_bytes
            return StrategyView(original, None, None, None)

        legacy.read.side_effect = read
        legacy.available_plan.return_value = self.source.start.strategy_plan
        return await super().build(
            transport,
            strategy=BffStrategyRuntime(legacy, Mock(), self.competition),
            products=BffProductRuntime(self.requests, self.completion),
            **changes,
        )


def test_http_auth_csrf_idempotency_b_dispatch_and_cross_owner(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = CompetitionMemory()
        provider = ProtocolTransport(key, memory)
        path = BASE + "/" + REPORT + "/strategy"
        headers = {**SAME_ORIGIN, "Idempotency-Key": str(UUID(int=765))}
        raw: dict[str, Any] = {
            "request": {
                "version": "strategic-competition-request-v1",
                "purpose": "Synthetic HTTP B acceptance",
                "platform": "Windows",
                "region": "US",
                "as_of": memory.source.clock.isoformat(),
                "selections": [
                    {
                        "report_id": REPORT,
                        "original_sha256": "a" * 64,
                        "role": "target",
                        "selection_reason": "Explicit synthetic target",
                    }
                ],
                "maximum_comparisons": 0,
                "choices": [],
            },
            "prior_attempt": None,
        }
        async with report_client(memory, provider) as client:
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 401
            assert (
                await client.post(path, json=raw, headers=headers)
            ).status_code == 403
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner)
            raw["request"]["selections"][0]["original_sha256"] = hashlib.sha256(
                detail.report_json_bytes
            ).hexdigest()
            assert (
                await client.post(path, json=raw, headers=headers)
            ).status_code == 403
            headers["X-GMI-CSRF"] = csrf
            no_id = {k: v for k, v in headers.items() if k != "Idempotency-Key"}
            assert (await client.post(path, json=raw, headers=no_id)).status_code == 400
            memory.competition.execute.assert_not_called()
            memory.requests.begin_extension.assert_not_called()
            response = await client.post(path, json=raw, headers=headers)
            assert response.status_code == 200
            secure(response)
            assert (
                response.json()["data"]["original_sha256"]
                == hashlib.sha256(detail.report_json_bytes).hexdigest()
            )
            assert memory.competition.execute.await_count == 1
            assert memory.competition.execute.call_args.args[2].maximum_comparisons == 0
            assert memory.completion.finish.call_count == 1
            memory.replay = True
            replay = await client.post(path, json=raw, headers=headers)
            assert replay.status_code == 202
            assert memory.competition.execute.await_count == 1
            assert memory.completion.finish.call_count == 1
            assert memory.requests.close_unfinished.call_count == 1
            owned_read = await client.get(path, headers=SAME_ORIGIN)
            assert owned_read.status_code == 200
            secure(owned_read)
            assert (
                owned_read.json()["data"]["original_sha256"]
                == hashlib.sha256(detail.report_json_bytes).hexdigest()
            )
            _, other_csrf = await signed_in(client, provider, "synthetic-b")
            foreign_read = await client.get(path, headers=SAME_ORIGIN)
            assert foreign_read.status_code == 404
            secure(foreign_read)
            other = await client.post(
                path, json=raw, headers={**headers, "X-GMI-CSRF": other_csrf}
            )
            assert other.status_code == 404
            assert memory.requests.begin_extension.call_count == 2
            assert memory.saved[(owner, REPORT)] == detail

    asyncio.run(run())
