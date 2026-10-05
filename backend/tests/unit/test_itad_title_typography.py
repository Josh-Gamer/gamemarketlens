"""Exact product bindings tolerate title typography, never another edition."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.itad_projection import ItadSnapshot
from tools.verification.itad_fixtures import ITAD_ID, KEY, NOW, ItadFixture


def acquire(fixture: ItadFixture, *, aliases: tuple[str, ...] = ()) -> ItadSnapshot:
    return asyncio.run(
        ItadPriceSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(fixture.handle),
            utc_clock=lambda: NOW,
        ).acquire(
            igdb_id=1942,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
            expected_itad_id=ITAD_ID,
            allow_addon=True,
            verified_title_aliases=aliases,
        )
    )


def fixture_for_addon() -> ItadFixture:
    fixture = ItadFixture()
    fixture.title = "Synthetic Quest: Shadow of the Oak"
    fixture.lookup["game"]["title"] = "SYNTHETIC QUEST Shadow of the Oak"
    fixture.info["title"] = "Synthetic Quest Shadow of the Oak"
    fixture.info["type"] = "dlc"
    return fixture


@pytest.mark.parametrize(
    "supplier_title",
    [
        "Synthetic Quest Shadow of the Oak",
        "SYNTHETIC QUEST: SHADOW OF THE OAK",
        " Synthetic  Quest:\u00a0Shadow of the Oak ",
        "Synthetic Quest:Shadow of the Oak",
    ],
)
def test_exact_addon_typography_retains_supplier_title(supplier_title: str) -> None:
    fixture = fixture_for_addon()
    fixture.info["title"] = supplier_title
    result = acquire(fixture)
    assert len(fixture.requests) == 3
    assert result.binding.itad_id == ITAD_ID
    assert result.binding.steam_app_id == fixture.app_id
    assert result.title == supplier_title
    assert ItadSnapshot.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("stage", ["lookup", "info"])
@pytest.mark.parametrize(
    "wrong_title",
    [
        "Synthetic Quest",
        "Synthetic Quest: Shadow of the Oak Deluxe Edition",
        "Synthetic Quest: Shadow of the Oak Premium Bundle",
        "Synthetic Quest II: Shadow of the Oak",
        "Synthetic Quest: Shadow of the Elm",
        "Synthetic Quest: Shadow of the Oak + Soundtrack",
        "Synthetic Quest:ShadowoftheOak",
        "Synthetic Quest: Shadow of the Oak Remastered",
    ],
)
def test_typography_does_not_erase_product_identity(
    stage: str, wrong_title: str
) -> None:
    fixture = fixture_for_addon()
    row = fixture.info if stage == "info" else fixture.lookup["game"]
    row["title"] = wrong_title
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        acquire(fixture)
    assert len(fixture.requests) == 2


@pytest.mark.parametrize("mutation", ["appid", "uuid", "package", "expected", "prices"])
def test_matching_title_never_overrides_exact_binding(mutation: str) -> None:
    fixture = fixture_for_addon()
    other = "00000000-0000-4000-8000-000000000035"
    if mutation == "appid":
        fixture.info["appid"] += 1
    elif mutation == "uuid":
        fixture.info["id"] = other
    elif mutation == "package":
        fixture.info["type"] = "package"
    elif mutation == "expected":
        fixture.lookup["game"]["id"] = other
    else:
        fixture.prices[0]["id"] = other
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        acquire(fixture)
    assert len(fixture.requests) == (
        1 if mutation == "expected" else 3 if mutation == "prices" else 2
    )
