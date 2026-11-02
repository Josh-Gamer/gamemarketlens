"""Explicit synthetic source transports; socket isolation remains independent."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol
from unittest.mock import patch

import httpx


class SourceFixture(Protocol):
    def transport(self, provider: str) -> httpx.AsyncBaseTransport: ...


@contextmanager
def source_transports(fixtures: SourceFixture) -> Iterator[None]:
    """Route explicit and default clients to the same allowlisted fixture."""

    async def dispatch(request: httpx.Request) -> httpx.Response:
        provider = {
            "api.igdb.com": "igdb",
            "id.twitch.tv": "igdb",
            "api.isthereanydeal.com": "itad",
            "api.gamalytic.com": "gamalytic",
            "api.tavily.com": "official_web",
            "opencritic-api.p.rapidapi.com": "opencritic",
            "www.wikidata.org": "wikidata",
            "api.steampowered.com": {
                "/ISteamNews/GetNewsForApp/v2/": "steam_news",
                "/IUserReviewsService/GetAppReviews/v1/": "steam_reviews",
            }.get(request.url.path),
            "store.steampowered.com": (
                "steam_reviews"
                if request.url.path.startswith("/appreviews/")
                else "steam_store"
            ),
        }.get(request.url.host)
        assert provider is not None, "Unrequested fixture host."
        return await fixtures.transport(provider).handle_async_request(request)

    with (
        patch(
            "httpx.AsyncHTTPTransport",
            side_effect=lambda **_kwargs: httpx.MockTransport(dispatch),
        ),
        # HTTPX retains its constructor reference for the default client path.
        patch(
            "httpx._client.AsyncHTTPTransport",
            side_effect=lambda **_kwargs: httpx.MockTransport(dispatch),
        ),
    ):
        yield
