"""Optional alias timeouts never dispatch or poison the next identity lookup."""

import asyncio
from typing import Any, cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.identity.transport import IdentityTransport
from game_market_intel.identity.wikidata_transport import (
    WikidataHttpResponse,
    WikidataTransportTimeoutError,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission


class Admission:
    def __init__(self, *, expired: bool = False) -> None:
        self.expired = expired
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def discovery(self, *args: Any, **values: Any) -> dict[str, Any]:
        action = args[2]
        self.calls.append((action, values))
        return {
            "outcome": {
                "begin": "admitted",
                "permit": "optional_timeout" if self.expired else "permitted",
            }.get(action, "completed")
        }


class Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object, str, float]] = []

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("search", game_name, language, timeout_seconds))
        return WikidataHttpResponse(200, "application/json", None, False, b"{}")

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("entities", qids, language, timeout_seconds))
        return WikidataHttpResponse(200, "application/json", None, False, b"{}")


def discovery(admission: Admission) -> TrialIdentityTransport:
    return TrialIdentityTransport(
        cast(ResearchTrialAdmission, admission),
        UUID(int=1),
        cast(IdentityTransport, object()),
        isolate_provider_failures=True,
    )


@pytest.mark.parametrize("enrichment", [False, True])
def test_expired_optional_request_has_no_dispatch_or_failure(enrichment: bool) -> None:
    admission, upstream = Admission(expired=True), Client()

    async def run() -> None:
        transport = discovery(admission)
        client = TrialWikidataIdentityClient(
            transport, upstream, search_stage="wikidata:alias_search"
        )
        await transport.begin()
        with pytest.raises(WikidataTransportTimeoutError):
            if enrichment:
                await client.get_match_entities(("Q1",), "zh-Hans", timeout_seconds=1)
            else:
                await client.search_entities(
                    "Synthetic Orbit", "zh-Hans", timeout_seconds=1
                )
        await transport.close()
        assert not transport.failed and transport.failure is None
        assert transport.requests == 0 and not upstream.calls
        admission.expired = False
        fresh = discovery(admission)
        await fresh.begin()
        await TrialWikidataIdentityClient(fresh, upstream).search_entities(
            "合成轨道", "zh-Hans", timeout_seconds=2
        )
        await fresh.close()

    asyncio.run(run())
    assert [action for action, _ in admission.calls] == [
        "begin",
        "permit",
        "close",
        "begin",
        "permit",
        "observe",
        "close",
    ]
    assert all(
        not values["failed"] for action, values in admission.calls if action == "close"
    )
    assert upstream.calls == [("search", "合成轨道", "zh-Hans", 2)]


def test_alias_uses_english_lookup_and_original_language_enrichment() -> None:
    admission, upstream = Admission(), Client()

    async def run() -> None:
        transport = discovery(admission)
        client = TrialWikidataIdentityClient(
            transport, upstream, search_stage="wikidata:alias_search"
        )
        await transport.begin()
        await client.search_entities("Synthetic Orbit", "zh-Hant", timeout_seconds=2)
        await client.get_match_entities(("Q1",), "zh-Hant", timeout_seconds=1)
        await transport.close()

    asyncio.run(run())
    assert upstream.calls == [
        ("search", "Synthetic Orbit", "en", 2),
        ("entities", ("Q1",), "zh-Hant", 1),
    ]
    permits = [values for action, values in admission.calls if action == "permit"]
    assert [(v["key"], v["maximum_bytes"]) for v in permits] == [
        ("wikidata:alias_search", 131072),
        ("wikidata:match_enrichment", 1572864),
    ]


def test_optional_outcome_does_not_relax_the_original_search_contract() -> None:
    admission, upstream = Admission(expired=True), Client()

    async def run() -> None:
        transport = discovery(admission)
        await transport.begin()
        with pytest.raises(JointStop, match="internal_contract"):
            await TrialWikidataIdentityClient(transport, upstream).search_entities(
                "Synthetic Orbit", "en", timeout_seconds=1
            )
        await transport.close()
        assert transport.failure is not None

    asyncio.run(run())
    assert not upstream.calls
