"""Resource work never queues renders or occupies the ordinary BFF routes."""

from __future__ import annotations

import asyncio
import hashlib
import io
import threading
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pypdf import PdfReader

from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_bff_report_pdf import joint_original as joint_original
    from test_bff_report_pdf import saved_joint
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.integration.test_bff_report_pdf import joint_original as joint_original
    from tests.integration.test_bff_report_pdf import saved_joint
from game_market_intel.research_reports.joint_report import JointReportExport


def test_actual_bff_three_images_and_immediate_busy_with_session_read_available(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        auth = ProtocolTransport(key, memory)
        entered, release = threading.Event(), threading.Event()
        async with report_client(memory, auth) as client:
            owner, csrf = await signed_in(client, auth)
            detail = memory.add(owner, saved_joint(owner, joint_original))
            scenario = VisualScenario(game_id=1950)
            runtime = memory.report_runtime
            assert runtime is not None
            runtime.pdf.assets = scenario.provider(
                hashlib.sha256(detail.report_json_bytes).hexdigest(), owner
            )
            original = PdfEngine.render

            def controlled(
                self: PdfEngine,
                publication: Publication,
                cancelled: threading.Event,
                *,
                owner_user_id: UUID,
            ) -> bytes:
                assert memory.active == 0
                entered.set()
                assert release.wait(5), "Test-owned render release was not signaled"
                return original(
                    self, publication, cancelled, owner_user_id=owner_user_id
                )

            monkeypatch.setattr(PdfEngine, "render", controlled)
            path = f"{BASE}/{detail.report.report_id}/pdf"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            first = asyncio.create_task(client.post(path, json={}, headers=headers))
            try:
                assert await asyncio.to_thread(entered.wait, 3)
                busy = await asyncio.wait_for(
                    client.post(path, json={}, headers=headers), 2
                )
                assert busy.status_code == 409 and busy.json()["errors"] == [
                    {"code": "pdf_busy"}
                ]
                current = await asyncio.wait_for(
                    client.get("/api/v1/session", headers=SAME_ORIGIN), 2
                )
                assert current.status_code == 200
            finally:
                release.set()
            response = await first
            assert response.status_code == 200
            reader = PdfReader(io.BytesIO(response.content))
            text = "\n".join(p.extract_text() for p in reader.pages)
            assert all(role in text for role in ("artwork", "cover", "screenshot"))
            assert "IGDB presentation images; research coverage is unchanged." in text
            assert sum(len(p.images) for p in reader.pages) >= 2
            assert scenario.calls == [
                "token",
                "validate",
                "metadata",
                "cdn",
                "cdn",
                "cdn",
                "revoke",
            ]
            assert memory.saved[(owner, detail.report.report_id)] == detail
            assert memory.active == 0 and len(memory.saved) == 1

    asyncio.run(run())
