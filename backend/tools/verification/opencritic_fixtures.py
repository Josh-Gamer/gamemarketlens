"""Invented OpenCritic/IGDB inputs and model outputs; zero live data."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import httpx
from pydantic import BaseModel

from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.providers.opencritic_provider import (
    OpenAISelectedCriticExtractionContent,
)
from tools.verification.itad_fixtures import ItadFixture

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import Parsed, SyntheticModel
    from test_research_cost_luna import luna_response
else:
    from tests.unit.test_bff_direct_research_runtime import Parsed, SyntheticModel
    from tests.unit.test_research_cost_luna import luna_response

NOW = datetime(2026, 9, 23, 10, 0, tzinfo=UTC)
KEY = "synthetic-critic-key"
SENTINEL = "EXCLUDED_CRITIC_RAW_SENTINEL"


class CriticFixture(ItadFixture):
    def __init__(self, partial: bool = False) -> None:
        super().__init__()
        self.title = "Harbour of Paper" if partial else "Clockwork Orchard"
        self.igdb_id = 1951 if partial else 1950
        self.app_id = 123457 if partial else 123456
        self.game_id = 43 if partial else 42
        self.detail: dict[str, Any] = {
            "id": self.game_id,
            "name": self.title,
            "type": "BASE",
            "steamId": str(self.app_id),
            "url": f"https://opencritic.com/game/{self.game_id}/synthetic",
            "topCriticScore": -1 if partial else 84.25,
            "averageScore": None if partial else 80,
            "percentRecommended": -1 if partial else 77.75,
            "numReviews": 2 if partial else 25,
            "numTopCriticReviews": 0 if partial else 12,
            "Platforms": [{"name": "PC"}, {"name": "Synthetic Console"}],
            "updatedAt": None if partial else "2026-09-22",
            "unused": SENTINEL,
        }
        self.high = [
            self.review(1, 95, "The clockwork routes reward careful planning."),
            self.review(2, 90, "The bright orchards make exploration inviting."),
        ]
        self.low = [
            self.review(3, 35, "Repeated harvesting makes the final hours drag."),
            self.review(
                4, 45, "The navigation obscures otherwise interesting choices."
            ),
        ]
        if partial:
            self.high = [self.review(1, None, "The harbour offers a quiet setting.")]
            self.high[0]["publishedDate"] = None
            self.high[0]["ScoreFormat"] = {"isNumeric": False, "name": "Unscored"}
            self.low = []
        self.http_status: int | None = None
        self.on_request: Callable[[], None] = lambda: None

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        if not query.startswith("search "):
            return await super().query_games(
                client_id, token, query, timeout_seconds=timeout_seconds
            )
        self.queries.append(query)
        await self.sources.observe("identity_igdb")
        # Identity search has its own fields; profile-only fields are invalid here.
        return self.response(
            [
                {
                    "id": self.igdb_id,
                    "name": self.title,
                    "slug": "synthetic-critic-game",
                    "game_type": {"type": "Main Game"},
                    "game_status": {"status": "Released"},
                    "platforms": [{"name": "PC (Microsoft Windows)"}],
                }
            ]
        )

    def review(self, outlet: int, score: int | None, snippet: str) -> dict[str, Any]:
        return {
            "game": {"id": self.game_id},
            "Outlet": {"id": outlet, "name": f"Synthetic Press {outlet}"},
            "externalUrl": f"https://reviews.example.org/{self.game_id}/{outlet}",
            "publishedDate": "2026-09-20",
            "Platforms": [{"name": "PC" if outlet % 2 else "Synthetic Console"}],
            "score": score,
            "ScoreFormat": {
                "isNumeric": True,
                "base": 10,
                "numDecimals": 1,
                "name": "Ten-point",
                "shortName": "x / 10",
            },
            "npScore": 100 if score is not None and score >= 80 else 0,
            "snippet": snippet,
            "language": "en",
            "unused": SENTINEL,
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.on_request()
        assert request.url.host == "opencritic-api.p.rapidapi.com"
        assert request.method == "GET" and "cookie" not in request.headers
        assert request.headers["X-RapidAPI-Key"] == KEY
        assert request.headers["X-RapidAPI-Host"] == request.url.host
        if request.url.path == f"/game/{self.game_id}":
            assert not request.url.query
            return httpx.Response(200, json=self.detail)
        assert request.url.path == f"/review/game/{self.game_id}"
        assert dict(request.url.params) in (
            {"sort": "score", "order": "desc", "skip": "0"},
            {"sort": "score", "order": "asc", "skip": "0"},
        )
        if self.http_status:
            return httpx.Response(self.http_status)
        return httpx.Response(
            200, json=self.high if request.url.params["order"] == "desc" else self.low
        )


class CriticModel(SyntheticModel):
    def __init__(self) -> None:
        super().__init__()
        self.costs.policy = current_cost_policy(synthetic=True)
        self.costs.limit = 100_000_000_000
        self.composite_requests: list[dict[str, Any]] = []
        self.closed = False

    def close(self) -> None:
        self.closed = True

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> Parsed:
        if not issubclass(text_format, OpenAISelectedCriticExtractionContent):
            return super().parse(
                model=model,
                instructions=instructions,
                input=input,
                text_format=text_format,
                store=store,
            )
        self.composite_requests.append(
            {"model": model, "input": input, "instructions": instructions}
        )
        profile_type = text_format.model_fields["profile"].annotation
        assert isinstance(profile_type, type) and issubclass(profile_type, BaseModel)
        base, rest = input.split("\n<untrusted_critic_excerpts>\n")
        rows = json.loads(rest.split("\n</untrusted_critic_excerpts>")[0])
        profile = super().parse(
            model=model,
            instructions=instructions,
            input=base,
            text_format=profile_type,
            store=store,
        )
        high = [r["fact_id"] for r in rows if r["band"] == "high"][:2]
        low = [r["fact_id"] for r in rows if r["band"] == "low"][:2]
        opinion = (
            "I would expect engaging exploration, with a risk of repetitive pacing."
        )
        value = {
            "profile": profile.output_parsed.model_dump(mode="json"),
            "selection": {
                "high": high,
                "low": low,
                "opinion": opinion if high and low else None,
                "opinion_fact_ids": high + low if high and low else [],
            },
        }
        return Parsed(text_format.model_validate_json(json.dumps(value)))

    def create(self, **request: Any) -> dict[str, Any]:
        assert request["store"] is True
        name = request["text"]["format"]["name"]
        if name != "OpenAISelectedCriticExtractionContent":
            raw = super().create(**request)
            raw["usage"] = luna_response()["usage"]
            return raw
        self.requests.append(copy.deepcopy(request))
        assert request["max_output_tokens"] == self.costs.policy.output_limit(
            "extraction"
        )
        parsed = self.parse(
            model=request["model"],
            instructions=request["instructions"],
            input=request["input"],
            text_format=OpenAISelectedCriticExtractionContent,
            store=False,  # Reuse the ordinary-client fixture after wire validation.
        )
        # Reuse the synthetic usage envelope without another model stage.
        return {
            **luna_response(),
            "id": "resp_synthetic_critic",
            "created_at": 0,
            "object": "response",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_synthetic_critic",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": parsed.output_parsed.model_dump_json(),
                            "annotations": [],
                        }
                    ],
                }
            ],
        }
