"""Invented ITAD/IGDB observations only; no copied supplier responses."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import httpx

from game_market_intel.identity.transport import IdentityHttpResponse
from tools.verification.metadata_research_sources import MetadataTransport

NOW = datetime(2026, 9, 19, 6, 0, tzinfo=UTC)
ITAD_ID = "00000000-0000-4000-8000-000000000061"
SENTINEL = "ITAD_ONLY_R4_SENTINEL"
KEY = "synthetic-itad-key-r4"


def offer(shop: int = 61) -> dict[str, Any]:
    return {
        "shop": {"id": shop, "name": "Steam" if shop == 61 else "GOG"},
        "price": {"amount": "EXACT_AMOUNT", "amountInt": 7, "currency": "USD"},
        "regular": {"amount": 100, "amountInt": 3, "currency": "USD"},
        "cut": 13,
        "voucher": None,
        "platforms": [{"id": 1, "name": "Windows"}],
        "drm": [],
        "timestamp": "2026-09-19T05:51:23Z",
        "expiry": None,
        "url": f"https://offers.example.invalid/{SENTINEL}/{shop}?affiliate=kept&x=%7C",
        "storeLow": {"amount": 1, "amountInt": 1, "currency": "USD"},
        "flag": "N",
        "future_extra": SENTINEL,
    }


def encoded(value: Any) -> bytes:
    # The placeholder is fixture authoring only. The actual HTTP body contains
    # an exact JSON numeric token; it never passes through binary float.
    return (
        json.dumps(value, ensure_ascii=False)
        .replace('"EXACT_AMOUNT"', "89.123456789012")
        .encode("utf-8")
    )


class ItadFixture(MetadataTransport):
    def __init__(self) -> None:
        super().__init__("Synthetic Quest", 1942, "Q42")
        self.app_id = 1145360
        self.queries: list[str] = []
        self.requests: list[httpx.Request] = []
        self.lookup: dict[str, Any] = {
            "found": True,
            "game": {"id": ITAD_ID, "title": self.title},
        }
        self.info: dict[str, Any] = {
            "id": ITAD_ID,
            "title": self.title,
            "type": "game",
            "appid": self.app_id,
            "urls": {"game": f"https://isthereanydeal.com/game/{SENTINEL}/info/"},
            "reviews": [SENTINEL],
            "players": SENTINEL,
            "stats": SENTINEL,
        }
        self.prices: list[dict[str, Any]] = [
            {
                "id": ITAD_ID,
                "deals": [offer(), offer(35)],
                "historyLow": {"amount": 1, "amountInt": 1, "currency": "USD"},
            }
        ]

    def igdb_payload(self) -> list[dict[str, Any]]:
        value = super().igdb_payload()
        value[0]["platforms"] = [{"id": 6, "name": "PC (Microsoft Windows)"}]
        return value

    def bound_payload(self) -> list[dict[str, Any]]:
        value = self.igdb_payload()
        value[0]["external_games"] = [
            {
                "id": 61,
                "uid": str(self.app_id),
                "external_game_source": {"id": 1, "name": "Steam"},
            }
        ]
        return value

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        self.queries.append(query)
        if "external_games.uid" in query:
            await self.sources.observe("igdb_profile")
            return self.response(self.bound_payload())
        return await super().query_games(
            client_id, token, query, timeout_seconds=timeout_seconds
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.url.scheme == "https"
        assert request.url.host == "api.isthereanydeal.com"
        assert request.headers["ITAD-API-Key"] == KEY
        assert "cookie" not in request.headers
        values = {
            "/games/lookup/v1": self.lookup,
            "/games/info/v2": self.info,
            "/games/prices/v3": self.prices,
        }
        assert request.url.path in values, "Unexpected outbound request"
        return httpx.Response(
            200, stream=httpx.ByteStream(encoded(values[request.url.path]))
        )
