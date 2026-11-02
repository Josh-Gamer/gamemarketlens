"""Owned worker routing with real source adapters and mocked model/publication.

These tests prove phase selection and failure isolation, not SQL or live fees.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_event_collection import Probe
else:
    from tests.unit.test_event_collection import Probe


@pytest.mark.parametrize(
    "mode",
    [
        "mixed",
        "steam_fail",
        "web_fail",
        "absence",
        "model_unknown",
        "cancelled",
        "revoked",
        "unconfigured",
    ],
)
def test_v7_sources_finish_before_models_and_do_not_fall_back(mode: str) -> None:
    p = Probe()
    if mode in {"steam_fail", "absence"}:
        p.steam_status = "timeout"
    if mode in {"web_fail", "absence"}:
        p.web.http_status["search"] = 503
    p.web.cancelled = mode == "cancelled"
    p.web.revoked = mode == "revoked"

    def capture(execution: Any) -> tuple[object, bytes, bytes, Any]:
        assert p.steam.active and not p.web.active and execution == p.web.execution
        initial = p.web.captured
        return (
            dict(
                execution=canonical(execution).hex(),
                attempt=initial.attempt.model_dump(mode="json"),
                original=initial.original_bytes.hex(),
                target=canonical(initial.target).hex(),
                run_id=str(initial.run_id),
                candidate=None,
                prior_receipts=None,
                discovery=None,
                collection=None,
                bundle=None,
            ),
            execution.policy.model_dump_json().encode(),
            p.web.checkpoint.model_dump_json().encode(),
            p.web.now(),
        )

    p.steam.unit.strategy.capture_automatic_news_phase.side_effect = capture
    models = MagicMock()
    service = OwnedNewsPhase(
        p.steam.factory,
        p.web.executor,
        p.gate,
        models,
        web=None if mode == "unconfigured" else p.phase,
        transport=httpx.MockTransport(p.steam_http),
        clock=p.web.now,
    )
    artifact, published = MagicMock(), MagicMock()

    async def model(prepared: Any, **_: Any) -> Any:
        assert not p.steam.active and not p.web.active
        assert p.steam.saved.state == "known"
        assert all(
            row.state in {"finished", "released"} for row in p.web.journals.values()
        )
        assert len(prepared.records) == (1 if mode in {"steam_fail", "web_fail"} else 2)
        if mode == "model_unknown":
            raise ResearchCostUncertain()
        return artifact

    invocation = AsyncMock(side_effect=model)
    publication = AsyncMock(return_value=published)
    with (
        p.web.scope(),
        patch.object(service, "_models_and_close", invocation),
        patch(
            "game_market_intel.services.owned_news_phase.DurableEventPublication.publish_events",
            publication,
        ),
        patch(
            "game_market_intel.services.owned_news_phase.DurableNewsPublication.publish",
            new_callable=AsyncMock,
        ) as legacy,
    ):

        async def run() -> Any:
            async with asyncio.timeout(3):
                return await service.execute(
                    p.web.execution,
                    p.web.quote,
                    client_factory=MagicMock(),
                    cancelled=lambda: p.web.cancelled,
                    check=p.web.check,
                )

        if mode in {"model_unknown", "cancelled", "revoked", "unconfigured"}:
            with pytest.raises(
                (
                    ResearchCostUnavailable,
                    ResearchCostUncertain,
                    SessionAuthorizationRequired,
                )
            ):
                asyncio.run(run())
            publication.assert_not_called()
            if mode != "model_unknown":
                invocation.assert_not_called()
                assert not p.web.calls and not p.steam.requests
        else:
            assert asyncio.run(run()) is published
            publication.assert_awaited_once()
            args = publication.call_args.args
            assert args[1] == p.steam.saved
            assert args[2] is (None if mode == "absence" else artifact)
            assert publication.call_args.kwargs["checkpoint"] == p.web.checkpoint
            if mode == "absence":
                invocation.assert_not_called()
            else:
                invocation.assert_awaited_once()
        legacy.assert_not_called()
    models.reserve.assert_not_called()  # Mock model stage; no fee-admission claim.
