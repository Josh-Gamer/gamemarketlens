"""Protected continuation replay succeeds after one-use registry state is gone."""

from __future__ import annotations

import asyncio
import json
from contextlib import ExitStack
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.responses import Response

from game_market_intel.api import bff_report_continuation_http as continuation_http
from game_market_intel.api.bff_product_runtime import (
    BffProductRuntime,
    product_request_context,
)
from game_market_intel.api.bff_report_continuation_http import CONTINUATION_OPERATIONS
from game_market_intel.api.bff_report_continuation_models import (
    ContinuationRoute,
    continuation_request,
)
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationBrowserCapability,
    RegenerationIntentBinding,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_continuation_api import (
        ContinuationMemory,
        continuation_client,
    )
    from test_bff_report_continuation_models import payload
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_daily_product_usage import attempt
    from test_joint_game_evidence import scope
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_continuation_api import (
        ContinuationMemory,
        continuation_client,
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
    from tests.unit.test_bff_report_continuation_models import payload
    from tests.unit.test_daily_product_usage import attempt
    from tests.unit.test_joint_game_evidence import scope


@pytest.mark.parametrize("entry_state", ["busy", "rate"])
@pytest.mark.parametrize(
    ("index", "route", "capability"),
    [
        (0, "initial", "steam_store_profile"),
        (1, "initial", "player_feedback"),
        (3, "run", None),
        (4, "regeneration", "steam_store_profile"),
        (5, "regeneration", "player_feedback"),
    ],
)
def test_replay_does_not_consume_expired_authority_or_dispatch(
    key: rsa.RSAPrivateKey,
    index: int,
    route: ContinuationRoute,
    capability: RegenerationBrowserCapability | None,
    entry_state: str,
) -> None:
    async def run() -> None:
        memory = ContinuationMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            assert memory.direct is not None and memory.continuation is not None
            assert memory.continuation.registry._records == []
            requests = MagicMock(spec=OwnedProductRequestService)
            completion = MagicMock(spec=OwnedProductCompletionService)
            object.__setattr__(
                memory.direct.history,
                "products",
                BffProductRuntime(requests, completion),
            )
            product = attempt(owner=owner)
            body = payload(route, "submit")
            parsed = continuation_request(json.dumps(body).encode(), route)
            context = product_request_context(
                owner,
                product.attempt_id,
                f"continuation:{route}:{capability or 'direct'}",
                parsed,
            )
            product = product.model_copy(
                update={"request_sha256": context.request_sha256}
            )
            requests.read.return_value = product
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            path = CONTINUATION_OPERATIONS[index][1]
            missing = await client.post(path, headers=headers, json=body)
            assert missing.status_code == 400
            requests.read.assert_not_called()
            gate = memory.direct.admission
            for _ in range(2 if entry_state == "busy" else 3):
                with gate.admit("generation", owner=owner):
                    pass
            with ExitStack() as active:
                if entry_state == "busy":
                    active.enter_context(gate.admit("generation", owner=owner))
                response = await client.post(
                    path,
                    headers={**headers, "Idempotency-Key": str(product.attempt_id)},
                    json=body,
                )
                assert len(gate._buckets["generation"]) == 3
            assert not gate._generation_owners
            assert response.status_code == 202, response.text
            assert response.json()["data"]["operation"] == "research_product_status"
            assert response.json()["data"]["request_id"] == str(product.attempt_id)
            secure(response)
            requests.read.assert_called_once_with(owner, product.attempt_id)
            requests.begin.assert_not_called()
            requests.close_unfinished.assert_not_called()
            completion.finish.assert_not_called()
            assert memory.continuation.registry._records == []
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())


@pytest.mark.parametrize(
    "authority", ["current", "foreign_owner", "foreign_session", "expired"]
)
def test_joint_continuation_uses_owned_frozen_game_before_product_reservation(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, authority: str
) -> None:
    async def run() -> None:
        memory = ContinuationMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        execute = AsyncMock(return_value=Response("{}", media_type="application/json"))
        monkeypatch.setattr(continuation_http, "_execute_authorized", execute)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            assert memory.direct is not None and memory.continuation is not None
            session = next(iter(memory.rows))
            selected = scope(at=memory.now)
            descriptor = JointDescriptor(scope=selected, report_language="zh-TW")
            frozen = RegenerationIntentBinding(
                "report-000000000001",
                selected.research_object.research_object_id,
                selected.research_object.title,
                descriptor.operation,
                descriptor.report_family,
                descriptor,
                regeneration_scope_sha256(descriptor),
                "direct",
                None,
            )
            records = memory.continuation.registry
            issued = records.create_intent(
                UUID(int=999) if authority == "foreign_owner" else owner,
                UUID(int=998) if authority == "foreign_session" else session,
                frozen,
            )
            if authority == "expired":
                memory.monotonic = records._records[0].expires + 1
            requests = MagicMock(spec=OwnedProductRequestService)
            requests.read.return_value = None
            object.__setattr__(
                memory.direct.history,
                "products",
                BffProductRuntime(
                    requests, MagicMock(spec=OwnedProductCompletionService)
                ),
            )
            object.__setattr__(
                memory.direct.history,
                "strategy",
                BffStrategyRuntime(MagicMock(), MagicMock()),
            )
            body = {"regeneration_intent_id": issued.regeneration_intent_id}
            parsed = continuation_request(json.dumps(body).encode(), "run")
            value = attempt(owner=owner, now=memory.now, expanded=True)
            context = product_request_context(
                owner, value.attempt_id, "continuation:run:direct", parsed
            )
            value = value.model_copy(update={"request_sha256": context.request_sha256})
            start = ProductStart(value, False, None)
            requests.begin.return_value = start
            requests.close_unfinished.return_value = value.fail_after_fencing(
                memory.now
            )
            response = await client.post(
                CONTINUATION_OPERATIONS[3][1],
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Idempotency-Key": str(value.attempt_id),
                },
                json=body,
            )
            if authority == "current":
                assert response.status_code == 200, response.text
                requests.begin.assert_called_once_with(
                    context,
                    language="zh-TW",
                    strategy_enabled=True,
                    selected=selected.research_object,
                )
                assert records._records[0].state == "intent"
                execute.assert_awaited_once()
                assert execute.call_args.args[-1] is start
            else:
                assert response.status_code == 409, response.text
                requests.begin.assert_not_called()
                requests.close_unfinished.assert_not_called()
                execute.assert_not_awaited()
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
