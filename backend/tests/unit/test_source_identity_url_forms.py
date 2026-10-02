"""Offline URL-form audit across the five supported provider families."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from game_market_intel.identity.wikidata_models import WikidataIdentityProvenance
from game_market_intel.sources.igdb_game_profile import validate_canonical_igdb_game_url
from game_market_intel.sources.native_game_record import NativeGameRecord
from game_market_intel.sources.opencritic_critic import (
    OpenCriticSourceError,
    project_opencritic,
)
from game_market_intel.sources.steam_store_html import (
    validate_steam_store_canonical_url,
)


@pytest.mark.parametrize("suffix", ["quest--1", "quest---remastered", "7", "quest--1/"])
def test_igdb_profile_accepts_supported_slug_and_trailing_slash(suffix: str) -> None:
    url = f"https://www.igdb.com/games/{suffix}"
    assert validate_canonical_igdb_game_url(url) == url


@pytest.mark.parametrize("host", ["opencritic.com", "www.opencritic.com"])
@pytest.mark.parametrize(
    "path", ["/game/42", "/game/42/", "/game/42/quest--1", "/game/42/quest--1/"]
)
def test_critic_detail_and_native_record_preserve_url(host: str, path: str) -> None:
    url = f"https://{host}{path}"
    snapshot = project_opencritic(
        {"id": 42, "name": "Synthetic Quest", "type": "BASE", "url": url},
        [],
        igdb_id=1950,
        steam_app_id=None,
        title="Synthetic Quest",
        revision=1,
        expected_id=42,
        retrieved_at=datetime(2026, 10, 2, tzinfo=UTC),
        selection_method="author_confirmed_candidate",
    )
    assert snapshot.canonical_url == url
    record = NativeGameRecord(
        provider="opencritic", provider_id="42", title="Synthetic Quest", source_url=url
    )
    assert record.source_url == url


@pytest.mark.parametrize(
    "url",
    [
        "https://opencritic.com/game/43/quest/",
        "https://opencritic.com/game/42//",
        "https://opencritic.com/game/42/quest//",
        "https://opencritic.com/game/42/quest/reviews/",
        "https://opencritic.com/game/42/quest/?x=1",
        "https://opencritic.com/game/42/quest/#fragment",
        "https://opencritic.com/game/42/quest%2fother",
        "https://evil.example/game/42/quest/",
    ],
)
def test_critic_url_compatibility_does_not_change_identity_scope(url: str) -> None:
    with pytest.raises(OpenCriticSourceError):
        project_opencritic(
            {"id": 42, "name": "Synthetic Quest", "type": "BASE", "url": url},
            [],
            igdb_id=1950,
            steam_app_id=None,
            title="Synthetic Quest",
            revision=1,
            expected_id=42,
            retrieved_at=datetime(2026, 10, 2, tzinfo=UTC),
            selection_method="author_confirmed_candidate",
        )


@pytest.mark.parametrize(
    "path", ["/app/42", "/app/42/", "/app/42/Quest_Name", "/app/42/Quest_Name/"]
)
def test_steam_canonical_forms_preserve_exact_app_id(path: str) -> None:
    url = f"https://store.steampowered.com{path}"
    assert validate_steam_store_canonical_url(url, 42) == url


@pytest.mark.parametrize("host", ["isthereanydeal.com", "www.isthereanydeal.com"])
@pytest.mark.parametrize("path", ["/game/quest--1/info", "/game/quest--1/info/"])
def test_itad_native_record_retains_provider_link(host: str, path: str) -> None:
    url = f"https://{host}{path}"
    record = NativeGameRecord(
        provider="itad",
        provider_id="11111111-1111-1111-1111-111111111111",
        title="Synthetic Quest",
        source_url=url,
    )
    assert record.source_url == url


def test_wikidata_link_is_derived_from_exact_qid_not_a_slug() -> None:
    url = "https://www.wikidata.org/wiki/Q42"
    record = WikidataIdentityProvenance(wikidata_id="Q42", entity_url=url)
    assert record.entity_url == url
    with pytest.raises(ValidationError):
        WikidataIdentityProvenance(wikidata_id="Q43", entity_url=url)
