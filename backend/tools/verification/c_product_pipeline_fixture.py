"""Fictional C provider seams; runtime admission and SQL remain unmodified."""

from __future__ import annotations

import asyncio
import json

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.automatic_pipeline_fixture import Sources
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.daily_product_pipeline_setup import configure_local_cost
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.report_translation_execution_cases import Wire as LanguageWire
from tools.verification.strategy_wire import word


class NewsSources(Sources):
    def __init__(self):
        super().__init__()
        self.mode = "timeout"
        self.news_calls = []
        self.timed_out = []

    def transport(self, stream):
        if stream == "steam_news":

            async def news(request):
                assert request.url.path == "/ISteamNews/GetNewsForApp/v2/"
                assert request.method == "GET"
                app = int(request.url.params["appid"])
                assert app in {self.itad.app_id, self.itad.app_id + 1}
                self.news_calls.append((self.mode, app))
                blocked = (self.mode == "timeout" and app == self.itad.app_id + 1) or (
                    self.mode == "first-timeout" and app == self.itad.app_id
                )
                if blocked:
                    try:
                        await asyncio.Event().wait()
                    finally:
                        self.timed_out.append(app)
                    raise AssertionError("Blocked fixture unexpectedly returned.")
                if self.mode == "all-failed":
                    return httpx.Response(503)
                return httpx.Response(
                    200,
                    json={
                        "appnews": {
                            "appid": app,
                            "newsitems": [
                                {
                                    "appid": app,
                                    "gid": str(app),
                                    "title": "Fictional retained update",
                                    "url": f"https://example.test/news/{app}",
                                    "author": "",
                                    "contents": (
                                        "A fictional update adds a practice area."
                                    ),
                                    "date": int(request.url.params["enddate"]) - 1,
                                    "is_external_url": True,
                                    "feedname": "synthetic-news-feed",
                                    "feedlabel": "Synthetic",
                                }
                            ],
                        }
                    },
                )

            return httpx.MockTransport(news)
        original = super().transport(stream)

        async def profile(request):
            response = await original.handle_async_request(request)
            if (
                stream == "igdb"
                and request.url.host == "api.igdb.com"
                and b"external_games.game" in request.content
            ):
                rows = response.json()
                assert len(rows) == 1 and rows[0]["id"] in {1950, 1951}
                row = rows[0]
                row["external_games"] = [
                    {
                        "id": row["id"] + 10000,
                        "game": row["id"],
                        "uid": str(self.itad.app_id + row["id"] - 1950),
                        "external_game_source": {"name": "Steam"},
                    }
                ]
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(profile)


class NewsWire(ProductWire):
    mode = "timeout"

    def create(self, **request):
        name = request["text"]["format"]["name"]
        if name not in {"NewsEventDraft", "NewsEventReview"}:
            response = super().create(**request)
            if self.mode == "strategy-invalid" and name == "DraftSynthesis":
                response["output"][0]["content"][0]["text"] = "{}"
            return response
        self.observations.append(name)
        self.requests.append(request)
        self._assert_database_available()
        assert request["store"] and request["background"]
        assert request["tools"] == [] and request["tool_choice"] == "none"
        payload = json.loads(request["input"])
        records = [row["evidence"] for row in payload["records"]]
        assert records
        wording = word("Retained update.", "已保存动态。", "已保存動態。")
        if name == "NewsEventDraft":
            parsed = {
                "events": [
                    {
                        "event_id": f"event-{index}",
                        "subject_id": row["subject_id"],
                        "title": wording,
                        "summary": wording,
                        "state": "undetermined",
                        "quotes": [
                            {
                                "record_sha256": row["original_sha256"],
                                "text": row["statement"][:1200],
                            }
                        ],
                        "occurred": None,
                        "planned": None,
                        "updated": None,
                        "relation": "none",
                        "related_event_id": None,
                    }
                    for index, row in enumerate(records)
                ],
                "limitations": wording,
            }
        else:
            parsed = {
                "decisions": [
                    {
                        "event_id": event["event_id"],
                        "status": "limited",
                        "reason": wording,
                        "checked_record_sha256": [
                            quote["record_sha256"] for quote in event["quotes"]
                        ],
                    }
                    for event in payload["draft"]["events"]
                ],
                "checked_record_sha256": [row["original_sha256"] for row in records],
                "coverage": "complete_for_retained_input",
                "omitted_record_sha256": [],
                "limitations": wording,
            }
        if self.mode == "model-invalid":
            assert name == "NewsEventDraft"
            parsed = {}
        response = LanguageWire(self.admin).response_content(
            {**request, "input": '{"translation_units":[]}'}
        )
        response["output"][0]["content"][0]["text"] = json.dumps(parsed)
        operation = request["metadata"]["gml_operation_id"].replace("-", "")
        response["id"] = "resp_" + operation + "_" + name
        response["metadata"] = request["metadata"]
        return response


def activate_news(resources):
    admin, runtime, *_ = resources
    with admin.connect() as c:
        data = c.scalar(
            text(
                "SELECT p.policy FROM gmi.uniform_research_policies p "
                "JOIN gmi.uniform_research_control c USING(revision) "
                "WHERE c.singleton=1"
            )
        )
    assert data["version"] == "uniform-research-policy-v6"
    data.update(version="uniform-research-policy-v7", revision=data["revision"] + 1)
    data["news"] = dict(
        permission={
            **data["profile_permission"],
            "model_metrics": False,
            "authorization_reference": "fictional-queued-news",
        },
        cost=data["strategy_cost"],
        source_charge="explicitly-included-no-incremental-charge",
        feed_names=["synthetic-news-feed"],
        maximum_subjects=2,
        maximum_items=4,
        lookback_days=30,
    )
    policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    root = calibrated_cost_policy()
    with Session(runtime.operator_engine) as session:
        configure_local_cost(
            session, root, limit=10_000_000_000, concurrent=2, enabled=False
        )
        assert session.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        configure_local_cost(
            session, root, limit=10_000_000_000, concurrent=2, enabled=True
        )
        session.commit()
    return policy
