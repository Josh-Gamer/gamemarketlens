"""Only the bound account may use a fixed study case with current session and CSRF."""

from __future__ import annotations

import asyncio
import hashlib
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api import bff_quality_study
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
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
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


def test_study_requires_account_csrf_and_fixed_command(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    study = Mock()
    endpoint = "/api/v1/quality-study"

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(Mock(), Mock(), quality_study=study),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            body = {"ordinal": "1"}
            assert (
                await client.post(endpoint, json=body, headers=headers)
            ).status_code == 403
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            assert (
                await client.post(endpoint, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            for invalid in (
                {"ordinal": "18"},
                {"ordinal": "1", "prompt": "new input"},
                {"ordinal": "1", "confirmation": "invalid"},
            ):
                assert (
                    await client.post(endpoint, json=invalid, headers=headers)
                ).status_code == 400
            study.run.assert_not_called()
            study.run.return_value = {"ordinal": 1, "state": "reserved"}
            result = await client.post(endpoint, json=body, headers=headers)
            assert result.status_code == 200
            secure(result)
            assert result.json()["data"] == study.run.return_value
            study.run.assert_called_once()
            assert study.run.call_args.args[:3] == (owner, 1, None)

    asyncio.run(run())
