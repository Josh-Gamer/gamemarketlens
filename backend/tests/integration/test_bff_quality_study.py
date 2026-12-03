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
    paired = Mock()
    endpoint = "/api/v1/quality-study"

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(), Mock(), quality_study=study, paired_report=paired
                ),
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
            paired_body = {"ordinal": "22", "experiment": "paired"}
            assert (
                await client.post(endpoint, json=paired_body, headers=headers)
            ).status_code == 403
            paired.run.assert_not_called()
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            assert (
                await client.post(endpoint, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            reader = {"ordinal": "19", "experiment": "followup"}
            assert (
                await client.post(endpoint, json=reader, headers=headers)
            ).status_code == 403
            for ordinal in (
                "22",
                "23",
                "24",
                "33",
                "34",
                "37",
                "38",
                "48",
                "49",
                "59",
                "60",
                "61",
                "62",
                "63",
                "64",
                "65",
                "66",
                "67",
                "68",
                "69",
                "70",
                "71",
                "72",
                "73",
                "90",
                "91",
                "92",
                "93",
                "94",
                "95",
                "96",
                "97",
                "98",
                "99",
                "100",
            ):
                assert (
                    await client.post(
                        endpoint,
                        json={"ordinal": ordinal, "experiment": "followup"},
                        headers=headers,
                    )
                ).status_code == 403
            for invalid in (
                {"ordinal": "101", "experiment": "followup"},
                {
                    "ordinal": "100",
                    "experiment": "followup",
                    "confirmation": "00000000-0000-0000-0000-000000000000",
                },
                {"ordinal": "18"},
                {"ordinal": "23", "experiment": "paired"},
                {**paired_body, "model": "arbitrary"},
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
            assert (
                await client.post(endpoint, json=paired_body, headers=SAME_ORIGIN)
            ).status_code == 403
            paired.run.assert_not_called()
            paired.run.return_value = {"ordinal": 22, "state": "reserved"}
            result = await client.post(endpoint, json=paired_body, headers=headers)
            assert result.status_code == 200
            secure(result)
            assert result.json()["data"] == paired.run.return_value
            paired.run.assert_called_once()
            assert paired.run.call_args.args[:3] == (owner, 22, None)
            study.run.assert_called_once()

    asyncio.run(run())
