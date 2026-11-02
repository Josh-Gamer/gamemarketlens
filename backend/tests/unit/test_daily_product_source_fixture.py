"""Native pipeline source fixtures intercept the default HTTPX client too."""

import asyncio

import httpx
import pytest

from tools.verification.offline_source_transport import source_transports


@pytest.mark.parametrize(
    ("url", "provider_path"),
    [
        ("https://api.igdb.com/v4/games", "igdb/v4/games"),
        ("https://api.tavily.com/search", "official_web/search"),
        ("https://api.tavily.com/extract", "official_web/extract"),
    ],
)
def test_default_and_explicit_httpx_transports_use_offline_source_fixture(
    url: str, provider_path: str
) -> None:
    requests: list[str] = []

    class Fixture:
        def transport(self, provider: str) -> httpx.MockTransport:
            def respond(request: httpx.Request) -> httpx.Response:
                requests.append(provider + request.url.path)
                return httpx.Response(200, json={"fixture": True})

            return httpx.MockTransport(respond)

    async def run() -> None:
        with source_transports(Fixture()):
            for explicit in (False, True):
                transport = httpx.AsyncHTTPTransport() if explicit else None
                async with httpx.AsyncClient(
                    trust_env=False, transport=transport
                ) as client:
                    response = await client.get(url)
                    assert response.json() == {"fixture": True}

    asyncio.run(run())
    assert requests == [provider_path, provider_path]
