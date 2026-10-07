"""Invented six-stream HTTP and real-SDK MockTransport inputs; no live IO."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import httpx
from openai import OpenAI

from game_market_intel.research_reports.joint_contract import Stream
from tools.verification.itad_fixtures import ItadFixture
from tools.verification.opencritic_fixtures import CriticFixture
from tools.verification.steam_store_fixtures import StoreFixture

if TYPE_CHECKING:
    from test_research_cost_luna import luna_response
else:
    from tests.unit.test_research_cost_luna import luna_response


class JointFixtures:
    def __init__(self) -> None:
        self.critic = CriticFixture()
        self.itad = ItadFixture()
        self.itad.title = self.critic.title
        self.itad.igdb_id = self.critic.igdb_id
        self.itad.app_id = self.critic.app_id
        self.itad.lookup["game"]["title"] = self.critic.title
        self.itad.info.update(title=self.critic.title, appid=self.critic.app_id)
        self.store = StoreFixture(
            self.critic.title,
            self.critic.igdb_id,
            self.critic.app_id,
        )
        self.requests: list[tuple[Stream, str, str]] = []
        self.failures: dict[Stream, int] = {}

    def transport(self, stream: Stream) -> httpx.MockTransport:
        async def wire(request: httpx.Request) -> httpx.Response:
            self.requests.append((stream, request.method, request.url.path))
            assert "cookie" not in request.headers
            if stream in self.failures:
                return httpx.Response(self.failures[stream])
            if stream == "opencritic":
                return self.critic.handle(request)
            if stream == "itad":
                return self.itad.handle(request)
            if stream in {"steam_store", "steam_reviews"}:
                return await self.store.wire(request)
            if stream == "igdb":
                if request.url.host == "api.igdb.com":
                    assert request.method == "POST" and request.url.path == "/v4/games"
                    assert "where id = 1950;" in request.content.decode("utf-8")
                    return httpx.Response(200, json=self.itad.bound_payload())
                assert request.url.host == "id.twitch.tv"
                if request.url.path == "/oauth2/token":
                    return httpx.Response(
                        200,
                        json={
                            "access_token": "synthetic-token",
                            "expires_in": 3600,
                            "token_type": "bearer",
                        },
                    )
                if request.url.path == "/oauth2/validate":
                    return httpx.Response(
                        200,
                        json={
                            "client_id": "synthetic-client",
                            "scopes": [],
                            "expires_in": 3600,
                        },
                    )
                assert request.url.path == "/oauth2/revoke"
                return httpx.Response(200, content=b"")
            assert stream == "wikidata" and request.url.host == "www.wikidata.org"
            assert request.url.params["action"] == "wbgetentities"
            if request.url.params["props"] == "labels":
                ids = request.url.params["ids"].split("|")
                assert len(ids) <= 32
                return httpx.Response(
                    200,
                    json={
                        "entities": {
                            qid: {
                                "id": qid,
                                "labels": {
                                    "en": {
                                        "language": "en",
                                        "value": "Synthetic linked " + qid,
                                    }
                                },
                            }
                            for qid in ids
                        }
                    },
                )
            assert request.url.params["ids"] == "Q42"
            value = self.itad.wikidata_payload()
            # The adopted fixture's cross-ID is explicit and matches this game.
            claims = value["entities"]["Q42"]["claims"]
            claims.pop("P1733", None)
            claims.pop("P5794", None)
            return httpx.Response(200, json=value)

        return httpx.MockTransport(wire)


class JointSdkMock:
    """Synthetic facade preserves raw usage through a real SDK request/response."""

    def __init__(self, *, background: bool = False) -> None:
        self.background = background
        self.requests: list[dict[str, Any]] = []
        self.closed = False
        self.client = OpenAI(
            api_key="synthetic-joint-model-key",
            max_retries=0,
            http_client=httpx.Client(
                transport=httpx.MockTransport(self.wire),
                follow_redirects=False,
                trust_env=False,
            ),
        )

    @property
    def responses(self) -> JointSdkMock:
        return self

    def create(self, **request: Any) -> Any:
        wire = self.client.responses.with_raw_response.create(**request)
        return wire.http_response.json()

    def close(self) -> None:
        self.client.close()
        self.closed = True

    def wire(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert request.method == "POST" and "cookie" not in request.headers
        body = json.loads(request.content)
        self.requests.append(body)
        assert body["model"] == "gpt-6-luna"
        assert body["store"] is True
        assert body["stream"] is False
        assert body["background"] is self.background
        assert body["tools"] == [] and body["tool_choice"] == "none"
        assert body["reasoning"] == {"effort": "medium", "mode": "standard"}
        assert len(request.content) <= 262144
        schema = body["text"]["format"]["name"]
        evidence = json.loads(body["input"])
        if schema == "JointExtractionContent":
            assert body["max_output_tokens"] == 4096
            facts = evidence["facts"]
            high: list[str] = []
            low: list[str] = []
            for fact in facts:
                if fact["kind"] != "critic_entry":
                    continue
                entry = json.loads(fact["statement"])
                if entry["snippet"] and entry["normalized_score"] is not None:
                    (high if entry["band"] == "high" else low).append(fact["fact_id"])
            high, low = high[:3], low[:3]
            references = high + low
            content = {
                "selected_fact_ids": {
                    fact["fact_id"]: index < 48 for index, fact in enumerate(facts)
                },
                "critic_selection": {
                    "high": {
                        key: key in high
                        for key in evidence["critic_candidates"]["high"]
                    },
                    "low": {
                        key: key in low for key in evidence["critic_candidates"]["low"]
                    },
                    "opinion": (
                        "The selected critics suggest appealing exploration "
                        "with pacing concerns."
                    )
                    if references
                    else None,
                    "opinion_fact_ids": {
                        key: key in references
                        for key in (
                            *evidence["critic_candidates"]["high"],
                            *evidence["critic_candidates"]["low"],
                        )
                    },
                },
            }
        else:
            assert schema == "JointSynthesisContent"
            assert body["max_output_tokens"] == 6144
            content = {
                "primary_fact_ids": {
                    row["fact_id"]: index < 5
                    for index, row in enumerate(evidence["candidates"])
                }
            }
        return httpx.Response(
            200,
            json={
                **luna_response(),
                "id": "resp_joint_synthetic",
                "created_at": 0,
                "object": "response",
                "parallel_tool_calls": False,
                "tools": [],
                "tool_choice": "none",
                "output": [
                    {
                        "id": "msg_joint_synthetic",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(content),
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )
