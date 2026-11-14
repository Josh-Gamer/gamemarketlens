"""A failed saved-artwork status read keeps its safe database cause and 503."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from sqlalchemy.exc import OperationalError

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric import rsa
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_artwork import key as key
    from test_bff_report_artwork import saved as saved
    from test_bff_report_artwork import visual
    from test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.unit.test_bff_report_artwork import key as key
    from tests.unit.test_bff_report_artwork import saved as saved
    from tests.unit.test_bff_report_artwork import visual

from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


@pytest.mark.parametrize(
    ("state", "reason"), [("55P03", "lock_unavailable"), ("57014", "query_cancelled")]
)
def test_artwork_read_failure_is_correlated_without_private_sql(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    state: str,
    reason: str,
) -> None:
    secret = "PRIVATE_SQL_AND_CREDENTIAL_VALUE"
    reference = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"

    class DatabaseFailure(Exception):
        sqlstate = state

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, _ = await signed_in(client, provider)
            original = memory.add(owner, saved[0].validate())
            delivery, _ = visual("ready")
            delivery.admission.artwork_status.side_effect = OperationalError(
                secret, {"private": secret}, DatabaseFailure(secret)
            )
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            response = await client.get(
                f"/api/v1/reports/{original.report.report_id}/artwork",
                headers={**SAME_ORIGIN, "x-gml-request-id": reference},
            )
            assert response.status_code == 503
            secure(response)
            assert secret not in response.text
            delivery.lease.assert_not_called()

    receipts: list[str] = []
    app_for = ReportMemory.app_for

    def observed_app(memory: ReportMemory, provider: ProtocolTransport) -> FastAPI:
        app = app_for(memory, provider)
        app.add_middleware(RequestDiagnostics, sink=receipts.append)
        return app

    with patch.object(ReportMemory, "app_for", observed_app):
        asyncio.run(run())
    output = "\n".join(receipts)
    rows = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    events = [row for row in rows if row.get("visual_stage") == "artwork_status"]
    assert len(events) == 1
    assert events[0]["request_id"] == reference
    assert events[0]["failure_kind"] == "database"
    assert events[0]["database_reason"] == reason
    web = [row for row in rows if row.get("visual_stage") == "artwork_web_status"]
    assert [row["visual_outcome"] for row in web] == ["started", "failed"]
    assert web[-1]["database_reason"] == reason
    assert web[-1]["request_id"] == reference
    assert not any(row.get("visual_stage") == "artwork_pdf_status" for row in rows)
    assert secret not in output
