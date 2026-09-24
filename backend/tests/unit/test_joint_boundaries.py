"""Adversarial transport bounds and source failures with no live network."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        scope,
    )
    from test_joint_source_matrix import run_fixture
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        scope,
    )
    from tests.unit.test_joint_source_matrix import run_fixture


@pytest.mark.parametrize("failed", STREAMS)
def test_one_stream_timeout_does_not_take_other_source_budget(failed: Stream) -> None:
    fixture = JointFixtures()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        inner = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if stream == failed:
                raise httpx.ReadTimeout("Synthetic source timeout.", request=request)
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)

    result, admission, model = run_fixture(fixture, transport=transport)
    assert isinstance(result, JointReportExport)
    assert {row.stream for row in result.report.source_records} == (
        set(STREAMS) - {failed}
    )
    assert len(model.calls) == 2
    assert admission.actions[-1] == "close"


@pytest.mark.parametrize(
    "stream,url,method,body",
    [
        (
            "igdb",
            "https://api.igdb.com/v4/games",
            "POST",
            b"where id = 1950; limit 500;",
        ),
        ("steam_store", "https://store.steampowered.com/app/123456/?l=all", "GET", b""),
        (
            "steam_reviews",
            "https://store.steampowered.com/appreviews/123456?"
            "json=1&filter=recent&language=english&cursor=next&review_type=positive&"
            "purchase_type=all&num_per_page=20",
            "GET",
            b"",
        ),
        (
            "opencritic",
            "https://opencritic-api.p.rapidapi.com/review/game/42?"
            "sort=score&skip=0&order=desc&skip=10",
            "GET",
            b"",
        ),
        ("opencritic", "https://opencritic-api.p.rapidapi.com/game/43", "GET", b""),
        (
            "itad",
            "https://api.isthereanydeal.com/games/lookup/v1?appid=999",
            "GET",
            b"",
        ),
        (
            "itad",
            "https://api.isthereanydeal.com/games/prices/v3?"
            "country=US&shops=61,35&capacity=2&deals=false&vouchers=false",
            "POST",
            b'["other"]',
        ),
        (
            "itad",
            "https://api.isthereanydeal.com/games/prices/v3?"
            "country=GB&shops=61,35&capacity=2&deals=false&vouchers=false",
            "POST",
            b'["00000000-0000-4000-8000-000000000061"]',
        ),
        (
            "wikidata",
            "https://www.wikidata.org/w/api.php?action=wbsearchentities",
            "GET",
            b"",
        ),
        ("opencritic", "http://127.0.0.1/game/42", "GET", b""),
    ],
)
def test_out_of_scope_request_has_no_permit_or_dispatch(
    stream: Stream,
    url: str,
    method: str,
    body: bytes,
) -> None:
    selected = scope((stream,))
    admission = SyntheticAdmission(selected)
    calls: list[httpx.Request] = []

    def forbidden(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        pytest.fail("Out-of-scope request reached HTTP.")

    async def exercise() -> None:
        transport = JointSourceTransport(
            admission,
            JointRun(OWNER, RUN, MANIFEST, selected.sha256),
            GRANT,
            stream,
            selected,
            asyncio.Lock(),
            execution=JointExecution(NOW + timedelta(seconds=240), lambda: NOW),
            transport=httpx.MockTransport(forbidden),
            clock=lambda: NOW,
        )
        try:
            with pytest.raises(JointStop):
                await transport.handle_async_request(
                    httpx.Request(method, url, content=body),
                )
            assert transport.receipt.dispatches == 0
            assert transport.receipt.failure is not None
        finally:
            await transport.close_owned()

    asyncio.run(exercise())
    assert not admission.occupations and not calls


def test_wikidata_labels_have_one_fixed_batch_ceiling() -> None:
    selected = scope(("wikidata",))
    common = {
        "action": "wbgetentities",
        "format": "json",
        "formatversion": "2",
        "props": "labels",
        "languages": "en",
        "languagefallback": "1",
        "uselang": "en",
        "maxlag": "5",
    }
    for count in (32, 33):
        request = httpx.Request(
            "GET",
            "https://www.wikidata.org/w/api.php",
            params={
                **common,
                "ids": "|".join("Q" + str(i + 1) for i in range(count)),
            },
        )
        if count == 32:
            assert request_boundary("wikidata", selected, request) == ("labels", 262144)
        else:
            with pytest.raises(JointStop):
                request_boundary("wikidata", selected, request)


@pytest.mark.parametrize("size", [262144, 262145])
def test_transport_response_ceiling_is_exact_and_never_refunded(size: int) -> None:
    selected = scope(("opencritic",))
    admission = SyntheticAdmission(selected)

    async def exercise() -> None:
        from game_market_intel.research_reports.joint_contract import JointMissing

        transport = JointSourceTransport(
            admission,
            JointRun(OWNER, RUN, MANIFEST, selected.sha256),
            GRANT,
            "opencritic",
            selected,
            asyncio.Lock(),
            execution=JointExecution(NOW + timedelta(seconds=240), lambda: NOW),
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, content=b"x" * size),
            ),
            clock=lambda: NOW,
        )
        request = httpx.Request("GET", "https://opencritic-api.p.rapidapi.com/game/42")
        try:
            if size == 262144:
                response = await transport.handle_async_request(request)
                assert len(await response.aread()) == size
                await response.aclose()
            else:
                with pytest.raises(JointMissing, match="invalid_upstream_response"):
                    await transport.handle_async_request(request)
            assert transport.receipt.dispatches == transport.receipt.responses == 1
        finally:
            await transport.close_owned()

    asyncio.run(exercise())
    assert admission.occupations == ["detail"]
    assert admission.actions == ["observe"]
