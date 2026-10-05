"""Ambiguous purchase input cannot gain an authoritative product association."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.sources.steam_purchase import (
    SteamPurchaseCatalog,
    SteamPurchaseProduct,
)

if TYPE_CHECKING:
    from test_steam_purchase import bundle, page, parse
else:
    from tests.unit.test_steam_purchase import bundle, page, parse


DLC_CATALOG = (
    '<div class="game_area_dlc_section" id="gameAreaDLCSection">'
    '<div class="game_area_dlc_list"><form><div class="gameDlcBlocks">'
    '<a class="game_area_dlc_row" '
    'href="https://store.steampowered.com/app/101/Own_Skins/?snr=1_5_9__405">'
    "Own skins</a></div></form></div></div>"
)


def test_public_dlc_links_inside_cart_form_keep_ownership_without_form_fields() -> None:
    catalog = DLC_CATALOG.replace(
        "</form>",
        '<input name="appid" value="999">'
        + bundle(701, (100, 999))
        + '<meta itemprop="priceCurrency" content="CAD"></form>',
    )
    result = parse(page(bundle(members=(100, 101)) + catalog, addons=()))
    assert result.own_addon_app_ids == (101,)
    assert len(result.offers) == 1
    assert result.offers[0].membership == "base_and_own_addons"
    assert result.offers[0].currency == "USD"


@pytest.mark.parametrize(
    "opaque", ["script", "style", "iframe", "textarea", "noscript"]
)
def test_opaque_containers_cannot_supply_catalog_links(opaque: str) -> None:
    result = parse(
        page(
            bundle(members=(100, 101)) + f"<{opaque}>{DLC_CATALOG}</{opaque}>",
            addons=(),
        )
    )
    assert result.own_addon_app_ids == ()
    assert result.offers[0].membership == "unverified"


@pytest.mark.parametrize(
    "marker",
    ['class="game_area_dlc_section"', 'id="gameAreaDLCSection"'],
)
def test_unrecognized_form_context_does_not_supply_dlc_ownership(marker: str) -> None:
    result = parse(
        page(bundle(members=(100, 101)) + DLC_CATALOG.replace(marker, ""), addons=())
    )
    assert result.own_addon_app_ids == ()
    assert result.offers[0].membership == "unverified"


def test_duplicate_dlc_identity_inside_catalog_form_still_fails() -> None:
    catalog = DLC_CATALOG.replace(
        '<a class="game_area_dlc_row"',
        '<a class="game_area_dlc_row" href="https://store.steampowered.com/app/999/"',
    )
    result = parse(page(bundle(members=(100, 101)) + catalog, addons=()))
    assert result.status == "structure_changed"
    assert result.offers == ()


@pytest.mark.parametrize(
    ("attribute", "decoy"),
    [
        ('class="game_area_purchase_game_wrapper"', "unrelated"),
        ('class="game_area_dlc_row"', "unrelated"),
        ('rel="canonical"', "alternate"),
        ('itemprop="priceCurrency"', "name"),
        ('data-price-final="2347"', "999"),
        ('data-ds-bundleid="700"', "701"),
        ('content="USD"', "CAD"),
        ('id="bundle_purchase_label_700"', "unrelated"),
    ],
)
@pytest.mark.parametrize("decoy_first", [False, True])
def test_repeated_evidence_attributes_fail_regardless_of_order(
    attribute: str, decoy: str, decoy_first: bool
) -> None:
    name = attribute.split("=", 1)[0]
    other = f'{name}="{decoy}"'
    replacement = f"{other} {attribute}" if decoy_first else f"{attribute} {other}"
    html = page(bundle()).replace(attribute, replacement, 1)
    result = parse(html)
    assert result.status == "structure_changed"
    assert result.offers == ()


@pytest.mark.parametrize("field", ["m_bMustPurchaseAsSet", "m_nPackageID"])
def test_duplicate_bundle_json_keys_are_not_silently_overwritten(field: str) -> None:
    html = page(bundle())
    if field == "m_bMustPurchaseAsSet":
        html = html.replace(
            "&quot;m_bMustPurchaseAsSet&quot;: 0",
            "&quot;m_bMustPurchaseAsSet&quot;: 1, &quot;m_bMustPurchaseAsSet&quot;: 0",
        )
    else:
        html = html.replace(
            "&quot;m_nPackageID&quot;: 1000",
            "&quot;m_nPackageID&quot;: 999, &quot;m_nPackageID&quot;: 1000",
        )
    result = parse(html)
    assert result.offers == () and result.omitted_offers == 1


@pytest.mark.parametrize("value", [True, "101", 101.0])
@pytest.mark.parametrize("field", ["own_addon_app_ids", "included_app_ids"])
def test_member_ids_do_not_coerce_booleans_strings_or_floats(
    value: object, field: str
) -> None:
    data = parse(page(bundle())).model_dump(mode="json")
    if field == "own_addon_app_ids":
        data[field] = [value, 102]
    else:
        data["offers"][0][field] = [100, value, 102]
    with pytest.raises(ValidationError):
        SteamPurchaseCatalog.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("suffix", ["\n", "\r", "\t", " ", "\\", "\x7f"])
def test_url_parser_does_not_trim_control_characters(suffix: str) -> None:
    with pytest.raises(ValueError):
        SteamPurchaseProduct.from_url(
            "https://store.steampowered.com/app/100/" + suffix
        )
