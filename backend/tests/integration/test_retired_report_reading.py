"""Old standalone reports stay readable after their startup modes retire."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.igdb_itad_price_report import (
    itad_run_data,
    itad_save_request,
)
from game_market_intel.api.igdb_opencritic_report import (
    opencritic_run_data,
    opencritic_save_request,
)
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.storage.report_history_records import (
    PreparedAutomaticReportPublication,
)
from tools.verification.itad_fixtures import ItadFixture
from tools.verification.opencritic_fixtures import CriticFixture, CriticModel

if TYPE_CHECKING:
    import test_bff_report_continuation_api as base
    import test_itad_report as itad
    import test_opencritic_report as critic
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.unit import test_itad_report as itad
    from tests.unit import test_opencritic_report as critic
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )


async def historical_report(family: str) -> PreparedAutomaticReportPublication:
    # Retained shared services create canonical fixture bytes with fake providers.
    if family == "itad":
        result = await itad.service(ItadFixture(), SyntheticModel()).run(
            itad.selected()
        )
        data, descriptor = itad_run_data(itad.selected(), result)
        saved = itad_save_request(
            data, descriptor, AutomaticReportHistoryLineageRequest()
        )
    else:
        fixture = CriticFixture()
        result_critic = await critic.service(fixture, CriticModel()).run(
            critic.selected(fixture)
        )
        critic_data, critic_descriptor = opencritic_run_data(
            critic.selected(fixture), result_critic
        )
        saved = opencritic_save_request(
            critic_data, critic_descriptor, AutomaticReportHistoryLineageRequest()
        )
    return prepare_automatic_report_publication(saved)


@pytest.mark.parametrize("family", ["itad", "critic"])
def test_current_closed_boot_reads_historical_bytes_without_new_admission(
    family: str,
) -> None:
    async def run() -> None:
        prepared = await historical_report(family)
        memory = base.ContinuationMemory()
        memory.now = prepared.generated_at + timedelta(hours=2)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        sources, model = SyntheticSources(), SyntheticModel()
        provider = base.ProtocolTransport(key, memory)
        async with base.continuation_client(memory, provider, sources, model) as client:
            owner, _ = await base.signed_in(client, provider)
            with memory.report_factory(owner) as unit:
                unit.automatic_reports.stage_publication(
                    prepared, prepared.generated_at
                )
                unit.commit()
            original = memory.saved[(owner, prepared.report_id)]
            session_cookies = dict(client.cookies)
        assert memory.continuation is not None
        assert memory.continuation._closed
        # Fresh resources: no old startup window or reconstructed grant.
        async with base.continuation_client(memory, provider, sources, model) as client:
            client.cookies.update(session_cookies)
            session = await client.get("/api/v1/session", headers=base.SAME_ORIGIN)
            assert (
                session.status_code == 200 and session.json()["data"]["authenticated"]
            )
            csrf = session.json()["data"]["csrf_token"]
            assert memory.direct is not None
            object.__setattr__(
                memory.direct,
                "controlled_research",
                ControlledResearchAdmission(
                    ControlledResearchConfiguration(), lambda: memory.now
                ),
            )
            headers = dict(base.SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            path = "/api/v1/reports/" + prepared.report_id
            detail = await client.get(path, headers=headers)
            assert detail.status_code == 200, detail.text
            for kind, expected in (
                ("json", prepared.report_json_bytes),
                ("markdown", prepared.report_markdown_bytes),
            ):
                artifact = detail.json()["data"]["artifacts"][kind]
                downloaded = await client.get(
                    artifact["download_path"], headers=headers
                )
                assert downloaded.status_code == 200 and downloaded.content == expected
            denied = await client.post(
                base.CREATE.replace("{report_id}", prepared.report_id),
                headers=headers,
                json={},
            )
            assert denied.status_code == 503, denied.text
            assert denied.json()["errors"][0]["code"] == "research_cost_unavailable"
            assert (
                memory.saved[(owner, prepared.report_id)] == original
                and len(memory.publications) == 1
            )
            assert not sources.calls and not model.calls
            client.cookies.clear()
            other, csrf_other = await base.signed_in(client, provider, "synthetic-b")
            assert other != owner
            other_headers = dict(base.SAME_ORIGIN, **{"X-GMI-CSRF": csrf_other})
            assert (await client.get(path, headers=other_headers)).status_code == 404
            for artifact in detail.json()["data"]["artifacts"].values():
                assert (
                    await client.get(artifact["download_path"], headers=other_headers)
                ).status_code == 404
            assert not sources.calls and not model.calls

    asyncio.run(run())
