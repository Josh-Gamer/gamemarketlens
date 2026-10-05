"""Purchase identities, finite public prices and conservative bundle ownership."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from html import escape

import pytest
from pydantic import ValidationError

from game_market_intel.sources.steam_purchase import (
    SteamPurchaseCatalog,
    SteamPurchaseProduct,
)
from game_market_intel.sources.steam_purchase_html import project_steam_purchase_catalog

NOW = datetime(2026, 10, 4, tzinfo=UTC)


def bundle(
    identity: int = 700,
    members: tuple[int, ...] = (100, 101, 102),
    *,
    mode: int = 0,
    price: str = "2347",
) -> str:
    data = json.dumps(
        {
            "m_bMustPurchaseAsSet": mode,
            "m_rgItems": [
                {"m_nPackageID": 1000 + i, "m_rgIncludedAppIDs": [app]}
                for i, app in enumerate(members)
            ],
        }
    )
    return (
        f'<div class="game_area_purchase_game_wrapper" data-ds-bundleid="{identity}" '
        f'data-ds-bundle-data="{escape(data, quote=True)}">'
        f'<h2 id="bundle_purchase_label_{identity}">Buy Digital Deluxe Edition'
        "<span>BUNDLE (?)</span></h2>"
        f'<div class="game_purchase_discount" data-price-final="{price}">'
        '<div class="discount_final_price">$23.47</div></div></div>'
    )


PACKAGE = (
    '<div class="game_area_purchase_game_wrapper">'
    '<h1 id="game_area_purchase_section_add_to_cart_title_900">Buy Clockwork</h1>'
    '<div class="game_purchase_discount" data-price-final="1499">$14.99</div>'
    "</div>"
)


def page(
    offers: str,
    *,
    addons: tuple[int, ...] = (101, 102),
    currency: str = '<meta itemprop="priceCurrency" content="USD">',
) -> str:
    links = "".join(
        '<a class="game_area_dlc_row" '
        f'href="https://store.steampowered.com/app/{i}/?snr=1_5_9">'
        "Own add-on</a>"
        for i in addons
    )
    return (
        '<html lang="en"><head><link rel="canonical" '
        'href="https://store.steampowered.com/app/100/Clockwork/">'
        f"{currency}</head><body>{offers}{links}</body></html>"
    )


def parse(text: str) -> SteamPurchaseCatalog:
    return project_steam_purchase_catalog(text, steam_app_id=100, observed_at=NOW)


def test_package_and_deluxe_keep_their_own_identity_price_and_contents() -> None:
    result = parse(page(PACKAGE + bundle()))
    assert result.status == "available"
    assert result.country is None
    assert result.observed_at == NOW
    assert result.source_url == "https://store.steampowered.com/app/100/"
    base, deluxe = result.offers
    assert base.product.kind == "sub" and base.product.product_id == 900
    assert base.price_minor == 1499
    assert base.membership == "unverified"  # Purchase block is not a contents list.
    assert deluxe.product.kind == "bundle" and deluxe.product.product_id == 700
    assert deluxe.product.canonical_url == "https://store.steampowered.com/bundle/700/"
    assert deluxe.title == "Digital Deluxe Edition"
    assert deluxe.included_app_ids == (100, 101, 102)
    assert deluxe.membership == "base_and_own_addons"
    assert deluxe.price_minor == 2347 and deluxe.currency == "USD"
    assert deluxe.purchase_mode == "complete_set"
    assert SteamPurchaseCatalog.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("members", [(100, 999), (100, 101, 999)])
def test_other_games_never_become_owned_addons(members: tuple[int, ...]) -> None:
    result = parse(page(bundle(members=members)))
    assert result.offers[0].membership == "unverified"
    assert result.offers[0].included_app_ids == members


def test_preview_links_are_not_addon_ownership_proof() -> None:
    links = '<a href="https://store.steampowered.com/app/101/">DLC</a>'
    result = parse(page(bundle(members=(100, 101)) + links, addons=()))
    assert result.offers[0].membership == "unverified"


@pytest.mark.parametrize(
    "currency",
    [
        "",
        '<meta itemprop="priceCurrency" content="$">',
        '<meta itemprop="priceCurrency" content="USD">'
        '<meta itemprop="priceCurrency" content="CAD">',
    ],
)
def test_missing_or_conflicting_currency_does_not_guess_from_dollar_symbol(
    currency: str,
) -> None:
    result = parse(page(bundle(), currency=currency))
    assert result.offers[0].price_minor is None
    assert result.offers[0].currency is None
    assert result.offers[0].price_status == "unavailable"


@pytest.mark.parametrize("value", ["-1", "1.23", "NaN", "999999999", "١٢٣"])
def test_invalid_prices_stay_unavailable(value: str) -> None:
    result = parse(page(bundle(price=value)))
    assert result.offers[0].price_status == "unavailable"


def test_zero_price_and_must_buy_set_are_distinct_valid_observations() -> None:
    offer = parse(page(bundle(mode=1, price="0"))).offers[0]
    assert offer.price_minor == 0 and offer.price_status == "observed"
    assert offer.purchase_mode == "must_buy_set"


def test_no_purchase_block_is_explicitly_unavailable() -> None:
    assert parse(page("")).status == "unavailable"


def test_unrelated_duplicate_classes_do_not_discard_purchase_evidence() -> None:
    social = (
        '<a class="linkbar" href="https://community.example.test/" '
        'class="ttip">Community</a>'
    )
    expected = parse(page(PACKAGE + bundle()))
    assert parse(page(social + PACKAGE + bundle())) == expected
    assert parse(page(PACKAGE + bundle() + social)) == expected


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.replace("/app/100/Clockwork/", "/app/999/Other/"),
        lambda value: value.replace('rel="canonical"', 'rel="alternate"'),
        lambda value: (
            value
            + '<link rel="canonical" href="https://store.steampowered.com/app/100/">'
        ),
        lambda value: value + bundle(),
        lambda value: value.replace(
            'data-ds-bundleid="700"', 'data-ds-bundleid="700" data-ds-bundleid="701"'
        ),
    ],
)
def test_ambiguous_or_wrong_page_fails_purchase_projection(
    mutate: Callable[[str], str],
) -> None:
    result = parse(mutate(page(bundle())))
    assert result.status == "structure_changed"
    assert result.offers == ()


@pytest.mark.parametrize("members", [(100, 100), tuple(range(100, 109)), (999, 1000)])
def test_unbounded_duplicate_or_unrelated_bundle_is_omitted(
    members: tuple[int, ...],
) -> None:
    result = parse(page(bundle(members=members)))
    assert result.offers == () and result.omitted_offers == 1


def test_more_than_five_offers_and_twelve_addons_do_not_expand_bounds() -> None:
    result = parse(
        page(
            "".join(bundle(i, (100, 101)) for i in range(700, 707)),
            addons=tuple(range(101, 114)),
        )
    )
    assert len(result.offers) == 5 and result.omitted_offers == 2
    assert result.own_addon_app_ids == ()
    assert all(offer.membership == "unverified" for offer in result.offers)


def test_scripts_and_forms_never_supply_purchase_evidence() -> None:
    result = parse(page(f"<script>{bundle()}</script><form>{PACKAGE}</form>"))
    assert result.offers == ()


@pytest.mark.parametrize("kind", ["app", "sub", "bundle"])
def test_typed_candidate_links_do_not_conflate_equal_numeric_ids(kind: str) -> None:
    value = SteamPurchaseProduct.from_url(
        f"https://store.steampowered.com/{kind}/100/Example/"
    )
    assert value.kind == kind and value.product_id == 100
    assert value.canonical_url.endswith(f"/{kind}/100/")


@pytest.mark.parametrize(
    "url",
    [
        "https://store.steampowered.com.evil.test/app/100/",
        "https://store.steampowered.com@evil.test/app/100/",
        "http://store.steampowered.com/app/100/",
        "https://store.steampowered.com:443/app/100/",
        "https://store.steampowered.com/app/100/?token=private",
        "https://store.steampowered.com/app/100/#fragment",
        "https://store.steampowered.com/app/0/",
        "https://store.steampowered.com/app/0100/",
        "https://store.steampowered.com/app/4294967296/",
        "https://store.steampowered.com/app/%31/",
    ],
)
def test_invalid_candidate_links_never_authorize_a_product(url: str) -> None:
    with pytest.raises(ValueError):
        SteamPurchaseProduct.from_url(url)


def test_saved_purchase_claims_reject_forged_owned_addons_or_price() -> None:
    original = parse(page(bundle())).model_dump(mode="json")
    original["own_addon_app_ids"] = []
    with pytest.raises(ValidationError):
        SteamPurchaseCatalog.model_validate_json(json.dumps(original))
    original = parse(page(bundle())).model_dump(mode="json")
    original["offers"][0]["currency"] = None
    with pytest.raises(ValidationError):
        SteamPurchaseCatalog.model_validate_json(json.dumps(original))
