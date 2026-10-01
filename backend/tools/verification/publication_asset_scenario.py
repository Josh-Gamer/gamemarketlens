"""Three original synthetic images behind the actual IGDB HTTP adapter."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

import httpx

from game_market_intel.publication.assets import IgdbPresentationAssets, VisualAdmission
from tools.verification.publication_fixtures import BASIS, NOW, visual


@dataclass
class VisualScenario:
    failure: str = ""
    game_id: int = 14593
    screenshot_count: int = 1
    calls: list[str] = field(default_factory=list)

    def wire(self, request: httpx.Request) -> httpx.Response:
        assert "cookie" not in request.headers
        path = request.url.path
        if request.url.host == "images.igdb.com":
            self.calls.append("cdn")
            assert "authorization" not in request.headers
            assert "client-id" not in request.headers
            assert "synthetic-secret" not in str(request.url)
            if self.failure == "timeout":
                raise httpx.ReadTimeout("Synthetic timeout", request=request)
            if self.failure == "redirect":
                return httpx.Response(
                    302, headers={"location": "http://127.0.0.1/private"}
                )
            if self.failure == "404":
                return httpx.Response(404)
            if self.failure == "html":
                return httpx.Response(200, content=b"<html>not an image</html>")
            if self.failure == "oversize":
                return httpx.Response(
                    200, headers={"content-length": str(3 * 1024 * 1024 + 1)}
                )
            if self.failure == "compressed":
                return httpx.Response(200, headers={"content-encoding": "gzip"})
            return httpx.Response(
                200,
                content=visual(
                    portrait="cover_big" in path,
                    light="720p" in path and "screenshot-1" not in path,
                ),
            )
        if path == "/oauth2/token":
            self.calls.append("token")
            return httpx.Response(
                200, json={"access_token": "synthetic-token", "token_type": "bearer"}
            )
        if path == "/oauth2/validate":
            self.calls.append("validate")
            return httpx.Response(
                200,
                json={
                    "client_id": "synthetic-client",
                    "scopes": None if self.failure == "null-scopes" else [],
                    "expires_in": 3600,
                },
            )
        if path == "/oauth2/revoke":
            self.calls.append("revoke")
            return httpx.Response(200)
        assert str(request.url) == "https://api.igdb.com/v4/games"
        self.calls.append("metadata")
        assert f"where id = {self.game_id}; limit 1;" in request.content.decode()
        assert request.headers["authorization"] == "Bearer synthetic-token"
        asset = {
            "id": 1,
            "image_id": "original-synthetic",
            "width": 1600,
            "height": 900,
        }
        return httpx.Response(
            200,
            json=[
                {
                    "id": self.game_id,
                    "artworks": [asset],
                    "cover": {
                        **asset,
                        "id": 2,
                        "image_id": "synthetic-cover",
                        "width": 528,
                        "height": 748,
                    },
                    "screenshots": [
                        {
                            **asset,
                            "id": 3 + index,
                            "image_id": f"synthetic-screenshot-{index}",
                        }
                        for index in range(self.screenshot_count)
                    ],
                }
            ],
        )

    def provider(self, digest: str, owner: UUID) -> IgdbPresentationAssets:
        return IgdbPresentationAssets(
            VisualAdmission(
                self.game_id,
                digest,
                NOW - timedelta(seconds=1),
                NOW + timedelta(minutes=5),
                BASIS,
                True,
                True,
                True,
                owner,
            ),
            lambda: ("synthetic-client", "synthetic-secret"),
            httpx.MockTransport(self.wire),
            lambda: NOW,
        )
