"""Select the game's explicit website and preserve its other content."""

from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

import pytest

from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.official_site_metadata import igdb_official_sites
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import scope
else:
    from tests.unit.test_joint_game_evidence import scope

URL = "https://game.example.org/updates"
STORE = (
    Path(__file__).resolve().parents[1]
    / "fixtures/research_reports/steam_store_product_page_valid.html"
)
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def igdb_row(
    game: object = 1950, kind: str = "Official Website", url: str = URL
) -> dict[str, object]:
    return {"game": game, "type": {"type": kind}, "url": url}


def test_igdb_optional_relation_keeps_local_position_and_original_identity() -> None:
    selected = scope(("igdb",))
    adapter = JointIgdbIdentityAdapter(selected, include_official_sites=True)
    payload = JointFixtures().itad.bound_payload()
    original = JointIgdbIdentityAdapter(selected).project(
        payload, 1950, retrieved_at=NOW
    )
    payload[0]["websites"] = [igdb_row(kind="Steam"), igdb_row(game=777), igdb_row()]
    profile = adapter.project(payload, 1950, retrieved_at=NOW)
    assert profile.structured_projection == original.structured_projection
    assert profile.website_relations == ((2, URL),)
    assert original.website_relations == ()
    assert "websites.game,websites.type.type,websites.url" in adapter.build_query(1950)
    assert "websites" not in JointIgdbIdentityAdapter(selected).build_query(1950)
    assert len(payload[0]["websites"]) == 3


@pytest.mark.parametrize(
    "rows",
    [
        None,
        1,
        [igdb_row()] * 33,
        [igdb_row(game=True)],
        [igdb_row(url="http://game.example.org/")],
        [igdb_row(url="https://game.example.org/?token=abc")],
        [{"category": 1, "trusted": True, "url": URL, "game": 1950}],
    ],
)
def test_unusable_igdb_website_is_optional(rows: object) -> None:
    assert igdb_official_sites(rows, 1950) == ()


def store_links(
    contents: str, *, permitted: bool = True
) -> SteamStoreProductPageProjectionV1:
    block = (
        '<div id="appDetailsUnderlinedLinks" class="game_details">'
        '<div class="details_block">'
    )
    html = STORE.read_text(encoding="utf-8").replace(
        "</body>", block + contents + "</div></div></body>"
    )
    return project_steam_store_html(
        html,
        steam_app_id=1145360,
        expected_title="Hades",
        retrieved_at=NOW,
        include_official_site=permitted,
    )


def link(href: str, label: str = "Visit the website") -> str:
    return f'<a class="linkbar" href="{href}">{label}<img alt="External"></a>'


def test_only_the_official_steam_control_can_supply_the_selected_website() -> None:
    wrapped = "https://steamcommunity.com/linkfilter/?u=" + quote(URL, safe="")
    contents = link("https://community.example.org/", "Community") + link(wrapped)
    actual = store_links(contents)
    assert actual.website_url == URL
    legacy = store_links(contents, permitted=False)
    assert actual.canonical_dict() == legacy.canonical_dict()
    assert legacy.website_url is None


@pytest.mark.parametrize(
    "html",
    [
        link("http://game.example.org"),
        link(URL, "Community"),
        link(URL).removesuffix("</a>"),
        "<form>" + link(URL) + "</form>",
        link(URL)
        + '</div></div><div id="appDetailsUnderlinedLinks" class="game_details">'
        + '<div class="details_block">',
        '</div></div><div class="details_block"><div>' + link(URL),
        link(URL) + link("https://other.example.org"),
        link("https://steamcommunity.com/"),
        link("https://steamcommunity.com/linkfilter/?u=http%3A%2F%2Fgame.example.org"),
        link(
            "https://steamcommunity.com/linkfilter/"
            "?u=https%3A%2F%2Fgame.example.org&x=1"
        ),
    ],
)
def test_unusable_or_ambiguous_steam_link_keeps_description(html: str) -> None:
    result = store_links(html)
    assert result.website_url is None
    assert result.short_description and result.about_text
