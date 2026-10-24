"""Raw Store HTTP fixtures for the bounded task-PG verifier; never live traffic."""

from __future__ import annotations

import json
from typing import Any, cast

import httpx

from tools.verification.metadata_research_sources import MetadataTransport


class StoreFixture(MetadataTransport):
    def __init__(self, title: str, igdb_id: int, app_id: int) -> None:
        super().__init__(title, igdb_id, "Q42")
        self.app_id = app_id
        self.arrivals = 0
        self.html = self.sources.steam_html.replace("1145360", str(app_id)).replace(
            "Synthetic Quest", title
        )
        self.case = "ok"
        self.review_arrivals: list[str] = []

    async def wire(self, request: httpx.Request) -> httpx.Response:
        web_reviews = (
            request.url.host == "api.steampowered.com"
            and request.url.path == "/IUserReviewsService/GetAppReviews/v1/"
        )
        if request.url.path == f"/appreviews/{self.app_id}" or web_reviews:
            if web_reviews:
                fields = json.loads(request.url.params["input_json"])
                assert fields["appid"] == self.app_id
                language = fields["languages"][0]
                polarity = {1: "positive", 2: "negative"}[fields["review_type"]]
            else:
                language, polarity = (
                    request.url.params["language"],
                    request.url.params["review_type"],
                )
            self.review_arrivals.append(f"steam.reviews.{language}.{polarity}")
            assert request.method == "GET"
            assert "cookie" not in request.headers
            assert "authorization" not in request.headers
            response = await self.sources.fetch_reviews(
                self.app_id, cast(Any, language), cast(Any, polarity)
            )
            # Inspect the synthetic envelope, never a live review.
            assert len(json.loads(response.body)["reviews"]) == 4
            body = response.body
            if web_reviews:
                message = json.loads(body)
                del message["success"]
                body = json.dumps({"response": message}).encode("utf-8")
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                stream=httpx.ByteStream(body),
            )
        return self.handle(request)

    def selected_store(self) -> dict[str, Any]:
        return {
            "igdb_id": self.igdb_id,
            "selected_title": self.title,
            "steam_app_id": self.app_id,
            "steam_expected_title": self.title,
            "research_object_revision": 1,
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.arrivals += 1
        assert request.url == f"https://store.steampowered.com/app/{self.app_id}/"
        assert (
            "cookie" not in request.headers and "authorization" not in request.headers
        )
        if self.case in ("age", "redirect"):
            return httpx.Response(
                302,
                headers={
                    "Location": f"https://store.steampowered.com/agecheck/app/{self.app_id}/"
                    if self.case == "age"
                    else "https://example.invalid/"
                },
            )
        if self.case in ("429", "503"):
            return httpx.Response(int(self.case))
        if self.case == "timeout":
            raise httpx.ReadTimeout("synthetic bounded timeout")
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html"},
            stream=httpx.ByteStream(
                (self.html if self.case == "ok" else "<html></html>").encode()
            ),
        )

    def submission(self, pairing: dict[str, Any]) -> dict[str, Any]:
        return dict(
            self.selected_store(),
            handoff_stage="submit",
            **{
                name: pairing[name]
                for name in ("pairing_id", "pairing_token", "bridge_nonce")
            },
            capture_method="webextension_active_tab",
            capture_protocol="steam_store_browser_parser_capsule_v1",
            page_url=f"https://store.steampowered.com/app/{self.app_id}/",
            page_html=self.html.replace("<!doctype html>", "<!DOCTYPE html>"),
        )
