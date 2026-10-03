"""Original synthetic publication inputs; network transport is always mocked."""

from __future__ import annotations

import io
import threading
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
from PIL import Image, ImageDraw

from game_market_intel.publication.assets import (
    AssetBundle,
    IgdbPresentationAssets,
    VisualAdmission,
)
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_source_matrix import run_fixture
else:
    from tests.unit.test_joint_source_matrix import run_fixture

NOW = datetime(2026, 9, 27, 7, 0, tzinfo=UTC)
BASIS = "Original geometric test artwork created for GameMarketLens; CC0-1.0."


def visual(*, portrait: bool = False, light: bool = False) -> bytes:
    """Invented vector-like scenery, not a depiction of an existing game."""
    width, height = (528, 748) if portrait else (1600, 900)
    image = Image.new("RGB", (width, height), "#102534")
    draw = ImageDraw.Draw(image)
    for scanline in range(height):
        f = scanline / height
        color = (int(25 + 28 * f), int(64 + 39 * f), int(79 + 43 * f))
        if light:
            color = (int(210 - 40 * f), int(232 - 30 * f), int(228 - 30 * f))
        draw.line((0, scanline, width, scanline), fill=color)
    x, y, radius = width * 0.72, height * 0.24, width * 0.085
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill="#B7D9C9")
    for depth, mountain in ((0.52, "#265967"), (0.7, "#183C49"), (0.85, "#102A37")):
        points: list[tuple[float, float]] = [(0, height), (0, height * depth)]
        for i in range(11):
            points.append((width * i / 10, height * (depth - (i % 3) * 0.045)))
        points.extend(((width, height), (0, height)))
        draw.polygon(points, fill=mountain)
    for i in range(9):
        x = width * (0.34 + i * 0.055)
        y = height * (0.55 + (i % 3) * 0.05)
        draw.line((x, y, x, height * 0.88), fill="#8DB5AB", width=3)
        draw.ellipse((x - 12, y - 12, x + 12, y + 12), fill="#72AAA8")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def canonical(case: str) -> bytes:
    fixtures = JointFixtures()
    if case == "partial-cover":
        fixtures.failures["wikidata"] = 503
        fixtures.failures["opencritic"] = 503
    if case == "critic-without-excerpt":
        fixtures.critic.high[0]["snippet"] = None
    if case == "critic-unselected":
        fixtures.critic.high.extend(
            (
                fixtures.critic.review(5, 85, "The routes offer several detours."),
                fixtures.critic.review(6, 80, "An untranslated retained excerpt."),
            )
        )
    if case == "reader-boundaries":
        fixtures.critic.high[0].update(
            score=80,
            ScoreFormat={
                "isNumeric": True,
                "base": 20,
                "numDecimals": 1,
                "name": "Five-point",
                "shortName": "x / 5",
            },
        )
        fixtures.critic.detail.update(
            topCriticScore=92.86086956521739,
            averageScore=90.88088235294117,
            percentRecommended=96.66666666666667,
        )
    if case == "reader-percent":
        fixtures.critic.high[0].update(
            score=87,
            ScoreFormat={
                "isNumeric": True,
                "base": 1,
                "numDecimals": 0,
                "name": "Percentage",
                "shortName": "x%",
            },
        )
    exported, _, _ = run_fixture(fixtures)
    assert isinstance(exported, JointReportExport), "Synthetic report must validate"
    return exported.model_dump_json().encode("utf-8")


def prepared(
    case: str, *, original: bytes | None = None
) -> tuple[Publication, AssetBundle]:
    publication = from_joint(
        canonical(case) if original is None else original,
        exported_at=datetime.now(UTC),
    )
    assert publication.igdb_id is not None
    if case == "bilingual-no-image":
        return publication, AssetBundle(status="No game images: brand-only edition.")
    portrait = case == "partial-cover"
    field = "cover" if portrait else "artworks"
    asset = {
        "id": 101,
        "image_id": "synthetic-geometric-art",
        "width": 528 if portrait else 1600,
        "height": 748 if portrait else 900,
    }
    metadata = {"id": publication.igdb_id, field: asset if portrait else [asset]}

    def wire(request: httpx.Request) -> httpx.Response:
        assert "cookie" not in request.headers
        if request.url.host == "images.igdb.com":
            assert "authorization" not in request.headers
            assert "client-id" not in request.headers
            return httpx.Response(200, content=visual(portrait=portrait))
        if request.url.path == "/oauth2/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-token",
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
        if request.url.path == "/oauth2/revoke":
            return httpx.Response(200, content=b"")
        assert request.url == "https://api.igdb.com/v4/games"
        assert f"where id = {publication.igdb_id};" in request.content.decode()
        return httpx.Response(200, json=[metadata])

    provider = IgdbPresentationAssets(
        VisualAdmission(
            publication.igdb_id,
            publication.canonical_sha256,
            NOW - timedelta(seconds=1),
            NOW + timedelta(minutes=5),
            BASIS,
            True,
            True,
            True,
            UUID(int=1),
        ),
        lambda: ("synthetic-client", "synthetic-secret"),
        httpx.MockTransport(wire),
        lambda: NOW,
    )
    assets = provider.prepare(
        publication.igdb_id,
        publication.canonical_sha256,
        threading.Event(),
        owner_user_id=UUID(int=1),
    )
    assert len(assets.images) == 1, assets.status
    assert dict(assets.requests) == {
        "twitch_token": 1,
        "twitch_validate": 1,
        "metadata": 1,
        "cdn": 1,
        "twitch_revoke": 1,
    }
    return publication, assets
