"""Trial preparation keeps incomplete response accounting terminal and durable."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any, cast
from uuid import UUID

import httpx
import pytest

from game_market_intel.api.bff_trial_bindings import TrialBindingTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission


def identity_runtime(**dependencies: Any) -> BffTrialResearch:
    """Use the real identity and preparation paths with offline collaborators."""
    unused = dict.fromkeys(
        (
            "history",
            "settings",
            "cost",
            "sources",
            "client",
            "supplements",
            "resources",
            "wikidata_identity",
        )
    )
    return BffTrialResearch(**{**unused, **dependencies})


class Admission:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def discovery(self, *args: Any, **values: Any) -> dict[str, Any]:
        action = args[2]
        self.calls.append((action, values))
        return {
            "outcome": {
                "begin": "admitted",
                "permit": "permitted",
            }.get(action, "completed")
        }


class BrokenStream(httpx.AsyncByteStream):
    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"partial"
        raise httpx.ReadError("synthetic")


@pytest.mark.parametrize("failure", ["partial", "oversize", "encoding"])
def test_unknown_body_stays_terminal_and_closes_owned_transport(failure: str) -> None:
    admission = Admission()

    def reply(request: httpx.Request) -> httpx.Response:
        if failure == "partial":
            return httpx.Response(200, stream=BrokenStream())
        if failure == "encoding":
            return httpx.Response(
                200, headers={"content-encoding": "unknown"}, content=b"x"
            )
        return httpx.Response(200, content=b"x" * 65537)

    async def run() -> None:
        transport = TrialBindingTransport(
            cast(ResearchTrialAdmission, admission),
            UUID(int=1),
            "opencritic",
            transport=httpx.MockTransport(reply),
        )
        await transport.begin()
        request = httpx.Request(
            "GET", "https://opencritic-api.p.rapidapi.com/game/search"
        )
        with pytest.raises(JointStop, match="dispatch_unknown"):
            await transport.handle_async_request(request)
        before = len(admission.calls)
        with pytest.raises(JointStop, match="dispatch_unknown"):
            await transport.handle_async_request(request)
        assert len(admission.calls) == before
        await transport.close_owned()

    asyncio.run(run())
    assert [action for action, _ in admission.calls] == [
        "begin",
        "permit",
        "finish",
        "close",
    ]
    assert admission.calls[-1][1] == {"failed": True}
    assert "maximum_bytes" not in admission.calls[-2][1]
