"""Native pipeline source fixtures intercept the default HTTPX client too."""

import asyncio

import httpx

from tools.verification.offline_source_transport import source_transports


def test_default_and_explicit_httpx_transports_use_offline_source_fixture() -> None:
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
                    response = await client.get("https://api.igdb.com/v4/games")
                    assert response.json() == {"fixture": True}

    asyncio.run(run())
    assert requests == ["igdb/v4/games", "igdb/v4/games"]
