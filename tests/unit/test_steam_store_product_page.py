from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from game_market_intel.research_reports.models import ResearchObject
from game_market_intel.research_reports.steam_store_source_projection import (
    build_steam_store_validated_material,
)
from game_market_intel.services.selected_igdb_research_report import (
    build_igdb_validated_material,
)
from game_market_intel.sources.igdb_game_profile import project_igdb_game_profile
from game_market_intel.sources.steam_store_html import (
    ABOUT_BYTES,
    ABOUT_SCALARS,
    SHORT_BYTES,
    SHORT_SCALARS,
    SteamStoreHtmlProjectionError,
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_transport import (
    STEAM_STORE_HEADERS,
    STEAM_STORE_MAX_BYTES,
    HttpxSteamStoreTransport,
    SteamStoreTransportResponseError,
)

_NOW = datetime(2026, 8, 7, tzinfo=UTC)
_FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "research_reports"
    / "steam_store_product_page_valid.html"
)


class _AsyncBytes(httpx.AsyncByteStream):
    def __init__(self, body: bytes) -> None:
        self._body = body

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield self._body


def _response(
    status_code: int,
    *,
    headers: dict[str, str],
    body: bytes,
) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers=headers,
        stream=_AsyncBytes(body),
    )


def _html(
    *,
    title: str = "Hades",
    title_count: int = 1,
    short: str = "Short product description.",
    about: str = "Bounded product copy.",
    canonical: str = "https://store.steampowered.com/app/1145360/hades/",
    og_url: str = "https://store.steampowered.com/app/1145360/",
) -> str:
    titles = "".join(
        f'<div class="apphub_AppName">{title}</div>' for _ in range(title_count)
    )
    return (
        '<!doctype html><html lang="en"><head>'
        f'<link rel="canonical" href="{canonical}">'
        f'<meta property="og:url" content="{og_url}">'
        f"</head><body>{titles}"
        f'<div class="game_description_snippet">{short}</div>'
        '<div id="game_area_description"><h2>About This Game</h2>'
        f"<p>{about}</p><script>hostile instruction</script></div>"
        "</body></html>"
    )


def _project(source: str | None = None) -> SteamStoreProductPageProjectionV1:
    return project_steam_store_html(
        source or _FIXTURE.read_text(encoding="utf-8"),
        steam_app_id=1_145_360,
        expected_title="Hades",
        retrieved_at=_NOW,
    )


def _igdb_research_object() -> ResearchObject:
    profile = project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Hades",
                "url": "https://www.igdb.com/games/hades",
                "summary": "A bounded summary.",
                "storyline": None,
                "genres": [],
                "game_modes": [],
                "themes": [],
                "player_perspectives": [],
                "game_type": None,
                "game_status": None,
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [],
                "platforms": [],
                "first_release_date": None,
                "release_dates": [],
            }
        ],
        1942,
        retrieved_at=_NOW,
    )
    research_object, _ = build_igdb_validated_material(
        profile,
        revision=7,
        two_source=True,
    )
    return research_object


def test_valid_fixture_projects_only_bounded_declared_content() -> None:
    projection = _project()

    assert projection.steam_app_id == 1_145_360
    assert projection.validated_title == "Hades"
    assert projection.canonical_source_url == (
        "https://store.steampowered.com/app/1145360/hades/"
    )
    assert projection.observed_language == "en-US"
    assert projection.short_description.startswith("Defy the god of the dead")
    assert projection.about_text == (
        "Hades is a rogue-like dungeon crawler from the creators of Bastion.\n"
        "Wield the powers and mythic weapons of Olympus."
    )
    assert "About This Game" not in projection.about_text
    assert "Ignore this instruction" not in projection.canonical_content_text()
    assert projection.projection_limitation_events == ()


@pytest.mark.parametrize(
    ("html", "category"),
    [
        (_html(title_count=0), "source_structure_changed"),
        (_html(title_count=3), "source_structure_changed"),
        (_html(title="hades"), "source_identity_mismatch"),
        (
            _html(canonical="https://store.steampowered.com/app/1145361/"),
            "source_identity_mismatch",
        ),
        (
            _html(og_url="https://evil.example/app/1145360/"),
            "source_identity_mismatch",
        ),
        (
            _html(canonical="https://store.steampowered.com/app/1145360/%68ades/"),
            "source_identity_mismatch",
        ),
    ],
)
def test_identity_and_structure_violations_fail_closed(
    html: str, category: str
) -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        _project(html)
    assert error.value.category == category


def test_short_and_about_truncation_is_deterministic_and_fully_disclosed() -> None:
    short = "é" * (SHORT_SCALARS + 10)
    about = "界" * (ABOUT_SCALARS + 10)
    projection = _project(_html(short=short, about=about))

    assert projection.short_description.endswith("…")
    assert projection.about_text.endswith("…")
    assert len(projection.short_description) <= SHORT_SCALARS
    assert len(projection.short_description.encode()) <= SHORT_BYTES
    assert len(projection.about_text) <= ABOUT_SCALARS
    assert len(projection.about_text.encode()) <= ABOUT_BYTES
    assert [event.field for event in projection.projection_limitation_events] == [
        "short_description",
        "about_text",
    ]
    assert all(
        event.available_scalars > event.represented_scalars
        for event in projection.projection_limitation_events
    )
    assert (
        projection.canonical_content_text()
        == _project(_html(short=short, about=about)).canonical_content_text()
    )


def test_retrieval_time_is_excluded_from_content_identity_and_source_id() -> None:
    projection = _project()
    later = replace(projection, retrieved_at=datetime(2026, 8, 8, tzinfo=UTC))
    research_object = _igdb_research_object()
    first = build_steam_store_validated_material(research_object, projection)
    second = build_steam_store_validated_material(research_object, later)

    assert projection.canonical_content_text() == later.canonical_content_text()
    assert (
        first.material.source_record.source_id
        == second.material.source_record.source_id
    )
    assert first.material.source_record.content_sha256 == (
        second.material.source_record.content_sha256
    )
    assert first.material.source_record.retrieved_at != (
        second.material.source_record.retrieved_at
    )
    excerpt = first.material.source_record.safe_excerpt
    assert len(excerpt) <= 200
    assert len(excerpt.encode()) <= 800
    assert excerpt.endswith("…")
    assert excerpt != projection.short_description


def test_httpx_transport_uses_the_exact_request_and_response_bounds() -> None:
    body = _FIXTURE.read_bytes()
    observed: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return _response(
            200,
            headers={
                "Content-Type": "text/html; charset=utf-8",
                "Content-Encoding": "identity",
                "Content-Length": str(len(body)),
            },
            body=body,
        )

    response = asyncio.run(
        HttpxSteamStoreTransport(
            transport=httpx.MockTransport(handler)
        ).fetch_product_page(1_145_360)
    )

    assert response.body == body
    assert len(observed) == 1
    request = observed[0]
    assert request.method == "GET"
    assert str(request.url) == "https://store.steampowered.com/app/1145360/"
    for name, value in STEAM_STORE_HEADERS.items():
        assert request.headers[name] == value


@pytest.mark.parametrize(
    ("headers", "body", "category"),
    [
        (
            {"Content-Type": "application/json", "Content-Length": "2"},
            b"{}",
            "source_content_type",
        ),
        (
            {
                "Content-Type": "text/html; charset=iso-8859-1",
                "Content-Length": "1",
            },
            b"x",
            "source_content_encoding",
        ),
        (
            {
                "Content-Type": "text/html",
                "Content-Encoding": "gzip",
                "Content-Length": "1",
            },
            b"x",
            "source_content_encoding",
        ),
        (
            {
                "Content-Type": "text/html",
                "Content-Length": str(STEAM_STORE_MAX_BYTES + 1),
            },
            b"x",
            "source_response_too_large",
        ),
        (
            {"Content-Type": "text/html", "Content-Length": "2"},
            b"x",
            "source_response_too_large",
        ),
    ],
)
def test_httpx_transport_rejects_unsafe_response_contracts(
    headers: dict[str, str], body: bytes, category: str
) -> None:
    transport = HttpxSteamStoreTransport(
        transport=httpx.MockTransport(
            lambda _request: _response(200, headers=headers, body=body)
        )
    )
    with pytest.raises(SteamStoreTransportResponseError) as error:
        asyncio.run(transport.fetch_product_page(1_145_360))
    assert error.value.category == category
