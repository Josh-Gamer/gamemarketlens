"""Saved original-language requests remain owned and readable before translation."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import canonical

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
    from tests.integration.test_bff_report_pdf import saved_joint


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_pending_translation_keeps_original_history_and_downloads(
    key: rsa.RSAPrivateKey, language: ReportLanguage
) -> None:
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    value = JointReportExport.model_validate_json(
        original.model_copy(
            update={
                "descriptor": original.descriptor.model_copy(
                    update={"report_language": language}
                )
            }
        ).model_dump_json()
    )

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, _ = await signed_in(client, provider)
            saved = memory.add(owner, saved_joint(owner, value))
            path = f"{BASE}/{saved.report.report_id}"
            reopened = await client.get(path, headers=SAME_ORIGIN)
            assert reopened.status_code == 200
            detail = reopened.json()["data"]
            assert detail["json_export"]["descriptor"]["report_language"] == language
            assert "presentation" not in detail["json_export"]
            for kind, expected in (
                ("json", saved.report_json_bytes),
                ("markdown", saved.report_markdown_bytes),
            ):
                response = await client.get(
                    path + "/artifacts/" + kind, headers=SAME_ORIGIN
                )
                assert response.status_code == 200 and response.content == expected
                assert response.headers["cache-control"] == "no-store"
            assert memory.saved[(owner, saved.report.report_id)] == saved
            other, _ = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 404

    asyncio.run(run())
