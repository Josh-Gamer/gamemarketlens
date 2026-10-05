"""Verified Steam aliases never replace AppID, catalog, type or edition guards."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from tools.verification.itad_fixtures import ITAD_ID, KEY, ItadFixture

if TYPE_CHECKING:
    import test_steam_edition as edition
    from test_itad_title_typography import acquire
    from test_source_binding_diagnostics import DiscoveryFixtures
    from test_verified_source_titles import prices
else:
    from tests.unit import test_steam_edition as edition
    from tests.unit.test_itad_title_typography import acquire
    from tests.unit.test_source_binding_diagnostics import DiscoveryFixtures
    from tests.unit.test_verified_source_titles import prices

ALIAS = "SYNTHETIC QUEST Δ"


@pytest.mark.parametrize("catalog", [edition.TITLE, ALIAS])
def test_edition_discovery_never_uses_base_title_alias(catalog: str) -> None:
    scope = edition.admission().scope
    raw = scope.model_dump()
    raw["bindings"] = tuple(
        {**b.model_dump(), "verified_title_aliases": (ALIAS,)}
        if b.stream == "steam_store"
        else b.model_dump()
        for b in scope.bindings
        if b.stream != "itad"
    )
    current = JointScope.model_validate(raw)
    fixture = DiscoveryFixtures()
    fixture.itad.lookup["game"]["title"] = catalog
    fixture.itad.info["title"] = catalog
    result = prices(fixture, (), current=current)
    assert any(b.stream == "itad" for b in result) == (catalog == edition.TITLE)
    assert any(path == "/games/prices/v3" for _, _, path in fixture.requests) == (
        catalog == edition.TITLE
    )


def aliased_fixture() -> ItadFixture:
    fixture = ItadFixture()
    fixture.title = "Synthetic Quest Delta"
    fixture.lookup["game"]["title"] = ALIAS
    fixture.info["title"] = ALIAS
    return fixture


def test_verified_alias_preserves_supplier_title_and_exact_ids() -> None:
    fixture = aliased_fixture()
    result = acquire(fixture, aliases=(ALIAS,))
    assert result.title == ALIAS
    assert result.binding.itad_id == ITAD_ID
    assert result.binding.steam_app_id == fixture.app_id
    assert len(fixture.requests) == 3


@pytest.mark.parametrize(
    "mutation",
    ["unverified", "appid", "missing_appid", "uuid", "type", "edition", "lookup"],
)
def test_alias_never_authorizes_another_product(mutation: str) -> None:
    fixture = aliased_fixture()
    if mutation == "appid":
        fixture.info["appid"] += 1
    elif mutation == "missing_appid":
        del fixture.info["appid"]
    elif mutation == "uuid":
        fixture.info["id"] = "00000000-0000-4000-8000-000000000099"
    elif mutation == "type":
        fixture.info["type"] = "package"
    elif mutation == "edition":
        fixture.info["title"] += " Deluxe Edition"
    elif mutation == "lookup":
        fixture.lookup["game"]["title"] = "Synthetic Quest"
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        acquire(fixture, aliases=() if mutation == "unverified" else (ALIAS,))
    assert len(fixture.requests) == 2


@pytest.mark.parametrize(
    "aliases",
    [
        ("",),
        ("x" * 181,),
        ("line\nbreak",),
        tuple(f"Alias {i}" for i in range(13)),
        (ALIAS, ALIAS),
    ],
)
def test_invalid_aliases_reject_before_provider_calls(aliases: tuple[str, ...]) -> None:
    fixture = aliased_fixture()
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        acquire(fixture, aliases=aliases)
    assert fixture.requests == []


@pytest.mark.parametrize("appid", [None, 1145360])
def test_native_price_alias_requires_verified_detail_appid(appid: int | None) -> None:
    fixture = aliased_fixture()
    del fixture.info["appid"]
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        asyncio.run(
            ItadPriceSource(
                SecretStr(KEY), transport=httpx.MockTransport(fixture.handle)
            ).acquire(
                igdb_id=None,
                steam_app_id=appid,
                title=fixture.title,
                revision=1,
                expected_itad_id=ITAD_ID,
                verified_title_aliases=(ALIAS,),
            )
        )
    assert len(fixture.requests) == (0 if appid is None else 1)
