"""Profile attempts at real HTTPX hooks, including default BFF composition."""

from __future__ import annotations

import asyncio
import json
import traceback
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_USER_AGENT,
    HttpxWikidataGameProfileClient,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
    WikidataGameProfileTransportResponseInvalidError,
    WikidataGameProfileTransportUpstreamError,
)

if TYPE_CHECKING:
    from test_backend_selected_igdb_wikidata_report_api import _request
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_bff_direct_research_runtime import NOW, wikidata_payload
else:
    from tests.integration.test_backend_selected_igdb_wikidata_report_api import (
        _request,
    )
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_bff_direct_research_runtime import NOW, wikidata_payload

CANARY = "PRIVATE-R4-QUERY-HEADER-BODY-ERROR"
ENTITY = "wikidata.profile.entity"
LABELS = "wikidata.profile.labels"


def entity_payload(linked: bool = True) -> dict[str, Any]:
    payload = wikidata_payload()
    payload["entities"]["Q42"]["descriptions"]["en"]["value"] = CANARY
    if linked:
        payload["entities"]["Q42"]["claims"]["P400"] = [
            {
                "type": "statement",
                "rank": "normal",
                "mainsnak": {
                    "snaktype": "value",
                    "property": "P400",
                    "datatype": "wikibase-item",
                    "datavalue": {
                        "type": "wikibase-entityid",
                        "value": {"entity-type": "item", "id": "Q6", "numeric-id": 6},
                    },
                },
            }
        ]
    return payload


class WireProbe:
    """Keep transport arrivals independent from hook receipts and client cleanup."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        handler: Callable[[httpx.Request], httpx.Response],
    ) -> None:
        self.requests: list[httpx.Request] = []
        self.clients: list[httpx.AsyncClient] = []
        self.closed = 0
        original = httpx.AsyncClient
        probe = self

        class Transport(httpx.MockTransport):
            async def aclose(self) -> None:
                probe.closed += 1
                await super().aclose()

        def respond(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return handler(request)

        def client(**kwargs: Any) -> httpx.AsyncClient:
            if "transport" in kwargs:
                # Preserve the separately injected, offline OIDC transport.
                return original(**kwargs)
            assert kwargs["auth"] is None and kwargs["cookies"] == {}
            assert kwargs["follow_redirects"] is False
            assert kwargs["trust_env"] is False
            assert kwargs.get("verify", True) is True
            # Test-only hostile wire values cannot select the receipt category.
            kwargs["headers"] = {
                "X-Private-Test": CANARY,
                "X-Category": "wikidata.search",
            }
            kwargs["params"] = {"private_query": CANARY}
            result = original(transport=Transport(respond), **kwargs)
            self.clients.append(result)
            return result

        monkeypatch.setattr(httpx, "AsyncClient", client)

    def assert_closed(self) -> None:
        assert all(client.is_closed for client in self.clients)
        assert self.closed == len(self.clients)

    def assert_wire_contract(self) -> None:
        for request in self.requests:
            assert request.url.host == "www.wikidata.org"
            assert request.url.path == "/w/api.php"
            assert request.url.params["action"] == "wbgetentities"
            assert request.url.params["maxlag"] == "5"
            assert request.headers["user-agent"] == WIKIDATA_GAME_PROFILE_USER_AGENT
            assert request.headers["accept-encoding"] == "gzip"
            assert (
                "cookie" not in request.headers
                and "authorization" not in request.headers
            )
            assert not any(
                key in request.headers
                for key in ("x-request-id", "x-boot", "traceparent")
            )


def assert_receipts(receipts: list[str], expected: list[str]) -> None:
    rows = [json.loads(line) for line in receipts]
    assert [row["category"] for row in rows] == expected
    assert [row["sequence"] for row in rows] == list(range(1, len(rows) + 1))
    assert len({row["boot"] for row in rows}) <= 1
    for row in rows:
        assert set(row) == {"receipt", "boot", "sequence", "utc", "event", "category"}
        assert row["receipt"] == "r3-research-v1"
        assert row["event"] == "http_attempt"
        assert row["utc"].endswith("+00:00")
    assert CANARY not in "\n".join(receipts)
    assert "Q42" not in "\n".join(receipts)
    assert "www.wikidata.org" not in "\n".join(receipts)


@pytest.mark.parametrize(
    ("scenario", "expected", "error"),
    [
        ("entity_only", [ENTITY], None),
        ("labels", [ENTITY, LABELS], None),
        ("primary_429", [ENTITY], "source_rate_limited"),
        ("primary_timeout", [ENTITY], "source_timeout"),
        ("primary_invalid", [ENTITY], "source_response_invalid"),
        ("labels_429", [ENTITY, LABELS], None),
        ("labels_timeout", [ENTITY, LABELS], None),
        ("labels_invalid", [ENTITY, LABELS], None),
    ],
)
def test_actual_profile_attempts(
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    expected: list[str],
    error: str | None,
) -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)

    def respond(request: httpx.Request) -> httpx.Response:
        labels = request.url.params["props"] == "labels"
        phase = "labels" if labels else "primary"
        if scenario == phase + "_timeout":
            raise httpx.ReadTimeout(CANARY, request=request)
        if scenario == phase + "_429":
            return httpx.Response(429, text=CANARY)
        if scenario == phase + "_invalid":
            return httpx.Response(
                200, headers={"Content-Type": "application/json"}, text=CANARY
            )
        if labels:
            return httpx.Response(
                200,
                json={
                    "entities": {
                        "Q6": {
                            "type": "item",
                            "id": "Q6",
                            "labels": {
                                "en": {"language": "en", "value": "Synthetic platform"}
                            },
                        }
                    }
                },
            )
        return httpx.Response(200, json=entity_payload(scenario != "entity_only"))

    wire = WireProbe(monkeypatch, respond)
    service = WikidataGameProfileSourceService(
        HttpxWikidataGameProfileClient(
            observation.wikidata_profile_entity_request,
            observation.wikidata_profile_labels_request,
        ),
        clock=lambda: NOW,
    )
    if error:
        with pytest.raises(WikidataGameProfileSourceError) as caught:
            asyncio.run(service.acquire("Q42", "en"))
        assert caught.value.category == error
        assert CANARY not in str(caught.value)
    else:
        profile = asyncio.run(service.acquire("Q42", "en"))
        limitations = json.dumps(profile.structured_projection.projection_limitations)
        assert ("linked_item_labels_unavailable" in limitations) == scenario.startswith(
            "labels_"
        )
        assert CANARY not in limitations
    assert_receipts(receipts, expected)
    assert len(wire.requests) == len(expected)
    assert [request.url.params["props"] == "labels" for request in wire.requests] == [
        category == LABELS for category in expected
    ]
    wire.assert_wire_contract()
    wire.assert_closed()


@pytest.mark.parametrize(
    "qids", [(), ("Q0",), ("Q1", "Q1"), tuple(f"Q{n}" for n in range(1, 34))]
)
def test_invalid_linked_ids_never_create_a_client_or_attempt(
    monkeypatch: pytest.MonkeyPatch, qids: tuple[str, ...]
) -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)
    wire = WireProbe(monkeypatch, lambda request: pytest.fail("Unexpected transport"))
    client = HttpxWikidataGameProfileClient(
        observation.wikidata_profile_entity_request,
        observation.wikidata_profile_labels_request,
    )
    with pytest.raises(WikidataGameProfileTransportResponseInvalidError):
        asyncio.run(client.get_linked_item_labels(qids, "en", timeout_seconds=5))
    assert receipts == []
    assert wire.requests == []
    assert wire.clients == []


def test_invalid_primary_input_never_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)
    wire = WireProbe(monkeypatch, lambda request: pytest.fail("Unexpected transport"))
    service = WikidataGameProfileSourceService(
        HttpxWikidataGameProfileClient(observation.wikidata_profile_entity_request)
    )
    with pytest.raises(ValueError):
        asyncio.run(service.acquire("invalid-" + CANARY, "en"))
    assert receipts == []
    assert wire.requests == []
    assert wire.clients == []


@pytest.mark.parametrize("stage", ["entity", "labels"])
@pytest.mark.parametrize("failure", ["hook", "sink", "cancel"])
def test_observation_failure_closes_without_retry_or_private_error(
    monkeypatch: pytest.MonkeyPatch, stage: str, failure: str
) -> None:
    receipts: list[str] = []
    calls: list[str] = []

    def sink(line: str) -> None:
        calls.append(line)
        if failure == "sink":
            raise RuntimeError(CANARY)
        receipts.append(line)

    observation = BffResearchObservation(sink)

    async def hook(request: httpx.Request) -> None:
        if failure == "hook":
            calls.append("hook")
            raise RuntimeError(CANARY)
        if failure == "cancel":
            calls.append("cancel")
            raise asyncio.CancelledError()
        await observation.wikidata_profile_entity_request(request)

    wire = WireProbe(
        monkeypatch, lambda request: pytest.fail("Hook must precede transport")
    )
    client = HttpxWikidataGameProfileClient(hook, hook)
    call = (
        client.get_entity("Q42", "en", timeout_seconds=8)
        if stage == "entity"
        else client.get_linked_item_labels(("Q6",), "en", timeout_seconds=5)
    )
    expected = (
        asyncio.CancelledError
        if failure == "cancel"
        else WikidataGameProfileTransportUpstreamError
    )
    with pytest.raises(expected) as caught:
        asyncio.run(call)
    assert CANARY not in "".join(traceback.format_exception(caught.value))
    assert len(calls) == 1
    assert receipts == []
    assert wire.requests == []
    assert len(wire.clients) == 1
    wire.assert_closed()


@pytest.mark.parametrize("stage", ["entity", "labels"])
def test_sink_failure_obeys_source_service_failure_rules(
    monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    receipts: list[str] = []
    attempted: list[str] = []

    def sink(line: str) -> None:
        category = json.loads(line)["category"]
        attempted.append(category)
        if category == "wikidata.profile." + stage:
            raise RuntimeError(CANARY)
        receipts.append(line)

    observation = BffResearchObservation(sink)
    wire = WireProbe(
        monkeypatch, lambda request: httpx.Response(200, json=entity_payload())
    )
    service = WikidataGameProfileSourceService(
        HttpxWikidataGameProfileClient(
            observation.wikidata_profile_entity_request,
            observation.wikidata_profile_labels_request,
        )
    )
    if stage == "entity":
        with pytest.raises(WikidataGameProfileSourceError) as caught:
            asyncio.run(service.acquire("Q42", "en"))
        assert caught.value.category == "source_upstream"
        assert CANARY not in "".join(traceback.format_exception(caught.value))
        assert len(wire.requests) == 0
        assert attempted == [ENTITY]
    else:
        profile = asyncio.run(service.acquire("Q42", "en"))
        assert "linked_item_labels_unavailable" in json.dumps(
            profile.structured_projection.projection_limitations
        )
        assert len(wire.requests) == 1
        assert attempted == [ENTITY, LABELS]
    assert CANARY not in "\n".join(receipts)
    wire.assert_closed()


@pytest.mark.parametrize("injected", [False, True])
@pytest.mark.parametrize("fail", [False, True])
def test_default_bff_profile_wiring_and_injected_factory_ownership(
    monkeypatch: pytest.MonkeyPatch, injected: bool, fail: bool
) -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)
    monkeypatch.setattr(resources_module, "BffResearchObservation", lambda: observation)
    probe = ResourceProbe(monkeypatch)
    config_values = synthetic_configuration()
    source_config = load_bff_application_configuration(config_values)
    config_values["GMI_BFF_RESEARCH_MODE"] = "closed"
    config = load_bff_application_configuration(config_values)
    assert config is not None and source_config is not None
    assert config.research.igdb_client_id is None
    # Explicit unit-test keys for the manually composed observer source graph;
    # the normal closed entry has neither these keys nor research resources.
    config = replace(config, research=source_config.research)

    def respond(request: httpx.Request) -> httpx.Response:
        if fail:
            raise httpx.ReadTimeout(CANARY, request=request)
        if request.url.params["props"] == "labels":
            return httpx.Response(200, json={"entities": {}})
        return httpx.Response(200, json=entity_payload())

    wire = WireProbe(monkeypatch, respond)

    class InjectedClient(HttpxWikidataGameProfileClient):
        def close(self) -> None:
            probe.events.append("close:injected-profile")

    factories = replace(
        probe.factories(),
        wikidata_profile=InjectedClient if injected else HttpxWikidataGameProfileClient,
    )
    owner = BffApplicationResources(config, factories)

    async def run() -> None:
        async with owner.history() as history, owner.research(history) as direct:
            assert direct._observation is observation
            # Composition/closed admission themselves cause no profile traffic.
            assert wire.requests == []
            from game_market_intel.research_reports.cost_policy import (
                ResearchCostUnavailable,
            )

            with pytest.raises(ResearchCostUnavailable):
                await direct.generate(
                    "combined",
                    SelectedIgdbWikidataResearchReportRequest.model_validate(
                        _request()
                    ),
                    owner=UUID(int=1),
                )
            assert wire.requests == []
            # Exercise the actually composed source below admission, only in this test.
            if fail:
                with pytest.raises(WikidataGameProfileSourceError):
                    await direct._wikidata.acquire("Q42", "en")
            else:
                await direct._wikidata.acquire("Q42", "en")

    asyncio.run(run())
    rows = [json.loads(line) for line in receipts]
    assert rows[0]["event"] == "startup" and rows[0]["mode"] == "closed"
    attempts = [row for row in rows if row["event"] == "http_attempt"]
    assert [row["category"] for row in attempts] == (
        [] if injected else [ENTITY] if fail else [ENTITY, LABELS]
    )
    assert [row["sequence"] for row in rows] == list(range(1, len(rows) + 1))
    assert len({row["boot"] for row in rows}) == 1
    assert len(wire.requests) == (1 if fail else 2)
    assert probe.events.count("close:injected-profile") == int(injected)
    assert probe.events.count("close:model") == 1
    assert owner._direct is None and owner._history is None
    wire.assert_closed()
