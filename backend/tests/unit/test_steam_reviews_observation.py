"""Default Reviews composition observes actual HTTPX hooks with no live network."""

from __future__ import annotations

import asyncio
import json
import traceback
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.steam_user_reviews import (
    HttpxSteamUserReviewsTransport,
    SteamUserReviewsCancelled,
    SteamUserReviewsError,
)

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_steam_store_controlled import START, selected
    from test_steam_user_reviews import _item, _lawful_text, _response
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_steam_store_controlled import START, selected
    from tests.unit.test_steam_user_reviews import _item, _lawful_text, _response

CANARY = "PRIVATE-REVIEW-OBSERVER-ERROR"


@pytest.mark.parametrize(
    "case,count,statuses",
    [
        ("complete", 4, ("collected", "collected")),
        ("empty", 4, ("collected", "collected")),
        ("partial", 3, ("source_unavailable", "collected")),
        ("unavailable", 2, ("source_unavailable", "source_unavailable")),
        ("timeout", 2, ("source_unavailable", "source_unavailable")),
        ("invalid", 2, ("source_unavailable", "source_unavailable")),
        ("cancel", 1, ()),
        ("sink", 0, ()),
    ],
)
def test_real_default_factory_hook_arrivals_and_safe_closure(
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    count: int,
    statuses: tuple[str, ...],
) -> None:
    receipts: list[str] = []
    attempted: list[str] = []
    arrivals: list[str] = []
    closed: list[bool] = []

    def sink(line: str) -> None:
        row = json.loads(line)
        if row["event"] == "http_attempt":
            attempted.append(row["category"])
            if case == "sink":
                raise RuntimeError(CANARY)
        receipts.append(line)

    observation = BffResearchObservation(sink)
    monkeypatch.setattr(resources_module, "BffResearchObservation", lambda: observation)
    probe = ResourceProbe(monkeypatch)
    values = synthetic_configuration()
    source_config = load_bff_application_configuration(values)
    values["GMI_BFF_RESEARCH_MODE"] = "closed"
    config = load_bff_application_configuration(values)
    assert config is not None and source_config is not None
    assert config.research.igdb_client_id is None
    # Observer-only legacy composition below admission uses explicit test keys.
    # Normal closed protected entry never constructs this source graph.
    config = replace(config, research=source_config.research)

    def respond(request: httpx.Request) -> httpx.Response:
        fields = json.loads(request.url.params["input_json"])
        assert fields["appid"] == 42 and fields["num_per_page"] == 20
        assert fields["filter"] == 1 and fields["purchase_type"] == 1
        assert fields["cursor"] == "*"
        assert set(request.url.params) == {"input_json"}
        assert len(fields["languages"]) == 1
        language = fields["languages"][0]
        polarity = {1: "positive", 2: "negative"}[fields["review_type"]]
        category = f"steam.reviews.{language}.{polarity}"
        arrivals.append(category)
        assert attempted[-1] == category
        assert request.method == "GET"
        assert request.url.host == "api.steampowered.com"
        assert request.url.path == "/IUserReviewsService/GetAppReviews/v1/"
        assert "cookie" not in request.headers
        assert "authorization" not in request.headers
        if case == "timeout":
            raise httpx.ReadTimeout(CANARY)
        if case == "unavailable" or case == "partial" and language == "english":
            return httpx.Response(503)
        items = (
            []
            if case == "empty"
            else [
                _item(
                    _lawful_text(cast(Any, language), index),
                    language=language,
                    voted_up=polarity == "positive",
                )
                for index in range(4)
            ]
        )
        message = json.loads(_response(items).body)
        del message["success"]
        body = (
            json.dumps({"response": message}).encode("utf-8")
            if case != "invalid"
            else b"invalid"
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=httpx.ByteStream(body),
        )

    class Transport(httpx.MockTransport):
        async def aclose(self) -> None:
            closed.append(True)
            await super().aclose()

    monkeypatch.setattr(
        httpx, "AsyncHTTPTransport", lambda **kwargs: Transport(respond)
    )
    factories = replace(
        probe.factories(),
        reviews_transport=HttpxSteamUserReviewsTransport,
        utc_clock=lambda: START,
    )
    resources = BffApplicationResources(config, factories)

    async def cancel() -> bool:
        return bool(arrivals) and case == "cancel"

    async def run() -> None:
        async with (
            resources.history() as history,
            resources.research(history) as direct,
        ):
            assert direct._observation is observation
            assert not arrivals
            with pytest.raises(ResearchCostUnavailable):
                await direct.generate("feedback", selected(), owner=UUID(int=1))
            assert not arrivals
            if case in ("cancel", "sink"):
                expected = (
                    SteamUserReviewsCancelled
                    if case == "cancel"
                    else SteamUserReviewsError
                )
                with pytest.raises(expected) as caught:
                    await direct._reviews.collect(42, cancel_probe=cancel)
                assert CANARY not in "".join(traceback.format_exception(caught.value))
            else:
                result = await direct._reviews.collect(42, cancel_probe=cancel)
                assert tuple(pair.status for pair in result.language_pairs) == statuses
                assert len(result.collected_strata) == statuses.count("collected") * 2
                assert sum(
                    stratum.counts.projected_count
                    for stratum in result.collected_strata
                ) == (0 if case == "empty" else statuses.count("collected") * 8)

    asyncio.run(run())
    assert len(arrivals) == count
    assert len(closed) == (1 if case == "sink" else count)
    assert attempted == (
        ["steam.reviews.english.positive"] if case == "sink" else arrivals
    )
    rows = [json.loads(line) for line in receipts]
    assert rows[0]["event"] == "startup"
    assert [row["sequence"] for row in rows] == list(range(1, len(rows) + 1))
    assert len({row["boot"] for row in rows}) == 1
    for row in rows[1:]:
        assert set(row) == {"receipt", "boot", "sequence", "utc", "event", "category"}
    assert not any(
        forbidden in "\n".join(receipts)
        for forbidden in (CANARY, "appreviews", "https://", "Synthetic", "steamid")
    )
    assert probe.events.count("close:model") == 1
    assert resources._direct is None and resources._history is None


def test_injected_factory_remains_owned_and_local_invalid_input_has_no_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch)
    values = synthetic_configuration()
    source_config = load_bff_application_configuration(values)
    values["GMI_BFF_RESEARCH_MODE"] = "closed"
    config = load_bff_application_configuration(values)
    assert config is not None and source_config is not None
    assert config.research.igdb_client_id is None
    # Observer-only legacy composition below admission uses explicit test keys.
    # Normal closed protected entry never constructs this source graph.
    config = replace(config, research=source_config.research)
    resources = BffApplicationResources(config, probe.factories())

    async def run() -> None:
        async with resources.history() as history, resources.research(history):
            assert probe.events.count("acquire:reviews") == 1

    asyncio.run(run())
    assert probe.events.count("close:reviews") == 1
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    transport = HttpxSteamUserReviewsTransport(
        request_hook=observer.steam_reviews_request
    )
    for app, language, polarity in (
        (0, "english", "positive"),
        (42, "unknown", "positive"),
        (42, "english", "unknown"),
    ):
        with pytest.raises(ValueError):
            asyncio.run(
                transport.fetch_reviews(app, cast(Any, language), cast(Any, polarity))
            )
    with pytest.raises(ValueError):
        asyncio.run(observer.steam_reviews_request(cast(Any, CANARY), "positive"))
    assert receipts == []
