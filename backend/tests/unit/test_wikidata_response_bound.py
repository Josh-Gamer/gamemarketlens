"""Wikidata receive bounds, rolling schema compatibility and unchanged projection."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import STREAMS, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_CONTENT_BYTES,
    HttpxWikidataGameProfileClient,
    WikidataGameProfileTransportResponseInvalidError,
)
from tools.verification.wikidata_response_fixtures import LargeWikidataFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import SyntheticAdmission, scope
    from test_joint_source_matrix import run_fixture
else:
    from tests.unit.test_joint_game_evidence import SyntheticAdmission, scope
    from tests.unit.test_joint_source_matrix import run_fixture


class BoundedAdmission(SyntheticAdmission):
    def __init__(self, bound: object) -> None:
        super().__init__(scope(STREAMS))
        self.bound = bound
        self.caps: list[tuple[str, str, int]] = []

    def command(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        result = super().command(*args, **kwargs)
        if result.get("outcome") == "source_ready" and self.bound is not None:
            return {**result, "wikidata_entity_response_bytes": self.bound}
        return result

    def permit(
        self, run: Any, grant: Any, stream: Any, key: str, maximum_bytes: int
    ) -> tuple[UUID, int]:
        self.caps.append((stream, key, maximum_bytes))
        return super().permit(run, grant, stream, key, maximum_bytes)


@pytest.mark.parametrize(
    "bound,size,acquired",
    [
        (None, 16000, True),
        (None, 644802, False),
        (1572864, 644802, True),
        (1572864, 1572864, True),
        (1572864, 1572865, False),
    ],
)
def test_only_admitted_successor_accepts_large_entity(
    bound: int | None, size: int, acquired: bool
) -> None:
    fixture = LargeWikidataFixtures(size)
    admission = BoundedAdmission(bound)
    result, _, _ = run_fixture(fixture, admitted=admission)
    assert isinstance(result, JointReportExport)
    outcome = next(item for item in result.outcomes if item.stream == "wikidata")
    assert (outcome.disposition == "acquired") is acquired
    assert (result.wikidata_projection is not None) is acquired
    wiki_caps = [
        (key, cap) for stream, key, cap in admission.caps if stream == "wikidata"
    ]
    assert wiki_caps[0] == ("entity", 524288 if bound is None else 1572864)
    assert len([key for key, _ in wiki_caps if key == "entity"]) == 1
    assert all(cap == 262144 for key, cap in wiki_caps if key == "labels")
    if acquired:
        assert result.wikidata_projection is not None
        assert len(json.dumps(result.wikidata_projection.canonical_dict()).encode()) < (
            WIKIDATA_GAME_PROFILE_CONTENT_BYTES
        )
    else:
        assert outcome.reason == "invalid_upstream_response"
        assert len(wiki_caps) == 1
    assert all(
        cap <= 1048576 for stream, _, cap in admission.caps if stream != "wikidata"
    )


@pytest.mark.parametrize("bound", [True, "1572864", 0, 524289, 1572865])
def test_invalid_server_hint_cannot_dispatch(bound: object) -> None:
    fixture = LargeWikidataFixtures(644802)
    admission = BoundedAdmission(bound)
    with pytest.raises(JointStop, match="internal_contract"):
        run_fixture(fixture, admitted=admission)
    assert not fixture.requests
    assert not admission.caps


@pytest.mark.parametrize("declared", [False, True])
def test_standalone_client_rejects_new_ceiling_without_retry(declared: bool) -> None:
    calls: list[httpx.Request] = []

    async def wire(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        headers = {"Content-Type": "application/json"}
        if declared:
            headers["Content-Length"] = "1572865"
        return httpx.Response(
            200, headers=headers, stream=httpx.ByteStream(b"x" * 1572865)
        )

    async def run() -> None:
        client = HttpxWikidataGameProfileClient(transport=httpx.MockTransport(wire))
        with pytest.raises(WikidataGameProfileTransportResponseInvalidError):
            await client.get_entity("Q42", "en", timeout_seconds=8)

    asyncio.run(run())
    assert len(calls) == 1


def test_successor_does_not_relax_exact_identity_or_label_bounds() -> None:
    selected = scope(("wikidata",))
    params = dict(
        action="wbgetentities",
        format="json",
        formatversion="2",
        ids="Q999",
        props="labels|descriptions|aliases|claims",
        languages="en",
        languagefallback="1",
        uselang="en",
        maxlag="5",
    )
    request = httpx.Request("GET", "https://www.wikidata.org/w/api.php", params=params)
    with pytest.raises(JointStop):
        request_boundary(
            "wikidata", selected, request, wikidata_entity_response_bytes=1572864
        )
    params["props"] = "labels"
    request = httpx.Request("GET", "https://www.wikidata.org/w/api.php", params=params)
    assert request_boundary(
        "wikidata", selected, request, wikidata_entity_response_bytes=1572864
    ) == ("labels", 262144)
