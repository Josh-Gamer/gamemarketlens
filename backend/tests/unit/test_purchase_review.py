"""Purchase verification spends only bounded page reads and preserves game IDs."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_direct_research_models import ResearchEnvelope
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_purchase_models import (
    PurchaseReview,
    PurchaseReviewRequest,
)
from game_market_intel.api.bff_purchase_review import review_purchase
from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.sources.steam_purchase import SteamPurchaseProduct

if TYPE_CHECKING:
    from test_research_trial_policy import OWNER
    from test_steam_identity_review import setup
    from test_steam_purchase import PACKAGE, bundle, page, parse
else:
    from tests.unit.test_research_trial_policy import OWNER
    from tests.unit.test_steam_identity_review import setup
    from tests.unit.test_steam_purchase import PACKAGE, bundle, page, parse


def product(kind: str = "bundle", identity: int = 700) -> SteamPurchaseProduct:
    return SteamPurchaseProduct.model_validate({"kind": kind, "product_id": identity})


def request_for(
    selection: object, selected: SteamPurchaseProduct | None
) -> PurchaseReviewRequest:
    return PurchaseReviewRequest.model_validate(
        {
            "action": "review_purchase",
            "stage": "inspect",
            "selection": selection,
            "product": selected,
        }
    )


def extras(members: tuple[int, ...] = (123456, 101, 102)) -> str:
    return (
        '<meta itemprop="priceCurrency" content="USD">'
        + bundle(members=members)
        + "".join(
            '<a class="game_area_dlc_row" '
            f'href="https://store.steampowered.com/app/{i}/">Add-on</a>'
            for i in (101, 102)
        )
    )


def test_review_and_confirm_purchase_preserves_all_source_bindings() -> None:
    runtime, admission, fixture, old = setup(existing=True)
    fixture.store.html += extras()
    original = admission.scopes[-1]
    request = request_for(old.selection, product())
    assert (
        validate_json_body(request.model_dump_json().encode(), "prepare_trial")
        == request
    )
    result = asyncio.run(review_purchase(runtime, OWNER, request))
    assert isinstance(result, PurchaseReview) and result.reviewed is not None
    assert ResearchEnvelope(data=result).data == result
    assert len(admission.scopes) == 1
    assert fixture.requests == [("steam_store", "GET", "/app/123456/")]
    # Price changes do not change the selected product or silently freeze a quote.
    fixture.store.html = fixture.store.html.replace(
        'data-price-final="2347"', 'data-price-final="1999"'
    )
    confirmed = request.model_copy(
        update={"stage": "confirm", "reviewed": result.reviewed}
    )
    identity = asyncio.run(review_purchase(runtime, OWNER, confirmed))
    assert isinstance(identity, JointIdentityData)
    revised = admission.scopes[-1]
    assert revised.bindings == original.bindings
    assert (
        revised.research_object.canonical_source_id
        == original.research_object.canonical_source_id
    )
    assert revised.research_object.revision != original.research_object.revision
    assert identity.purchase_selection == result.reviewed == revised.purchase_selection
    assert identity.purchase_selection.product.kind == "bundle"
    assert identity.purchase_selection.base_app_id == 123456
    assert identity.fresh_source_requests == 1
    assert len(admission.scopes) == 2 and len(fixture.requests) == 2


@pytest.mark.parametrize("case", ["missing", "foreign", "wrong_kind", "wrong_id"])
def test_unverified_product_never_becomes_a_confirmed_choice(case: str) -> None:
    runtime, admission, fixture, old = setup(existing=True)
    fixture.store.html += extras(
        (123456, 999) if case == "foreign" else (123456, 101, 102)
    )
    selected = product(
        "sub" if case == "wrong_kind" else "bundle",
        999 if case == "wrong_id" else 700,
    )
    if case == "missing":
        fixture.store.html = fixture.store.html.replace(
            "game_area_purchase_game_wrapper", "other"
        )
    result = asyncio.run(
        review_purchase(runtime, OWNER, request_for(old.selection, selected))
    )
    assert isinstance(result, PurchaseReview) and result.reviewed is None
    assert len(admission.scopes) == 1
    assert fixture.requests == [("steam_store", "GET", "/app/123456/")]


def test_changed_contents_after_inspection_do_not_persist() -> None:
    runtime, admission, fixture, old = setup(existing=True)
    original_html = fixture.store.html
    fixture.store.html += extras()
    request = request_for(old.selection, product())
    result = asyncio.run(review_purchase(runtime, OWNER, request))
    assert isinstance(result, PurchaseReview) and result.reviewed is not None
    fixture.store.html = original_html + extras((123456, 101))
    confirmation = request.model_copy(
        update={"stage": "confirm", "reviewed": result.reviewed}
    )
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(review_purchase(runtime, OWNER, confirmation))
    assert len(admission.scopes) == 1


def test_catalog_listing_is_read_only_and_missing_permission_spends_nothing() -> None:
    runtime, admission, fixture, old = setup(existing=True)
    fixture.store.html += extras()
    result = asyncio.run(
        review_purchase(runtime, OWNER, request_for(old.selection, None))
    )
    assert isinstance(result, PurchaseReview) and result.reviewed is None
    assert len(result.catalog.offers) == 1 and len(admission.scopes) == 1
    admission.provider = "igdb"
    with pytest.raises(JointStop, match="source_permission"):
        asyncio.run(review_purchase(runtime, OWNER, request_for(old.selection, None)))
    assert len(fixture.requests) == 1


def test_saved_choice_requires_the_same_bound_game() -> None:
    _, admission, _, _ = setup(existing=True)
    chosen = SteamPurchaseSelection.from_catalog(parse(page(bundle())), product())
    with pytest.raises(ValueError, match="bound Steam game"):
        JointScope.model_validate(
            admission.scopes[-1].model_dump() | {"purchase_selection": chosen}
        )


@pytest.mark.parametrize("contents", [(100,), (100, 101, 102)])
def test_package_uses_explicit_complete_included_app_ids(
    contents: tuple[int, ...],
) -> None:
    import json
    from html import escape

    data = escape(
        json.dumps(
            {
                "m_bMustPurchaseAsSet": 0,
                "m_rgItems": [
                    {"m_nPackageID": 900, "m_rgIncludedAppIDs": list(contents)}
                ],
            }
        ),
        quote=True,
    )
    raw = bundle()
    start = raw.index('data-ds-bundle-data="') + len('data-ds-bundle-data="')
    end = raw.index('"', start)
    raw = raw[:start] + data + raw[end:]
    catalog = parse(page(PACKAGE + raw))
    offer = catalog.offers[0]
    assert offer.included_app_ids == contents
    assert offer.membership == (
        "base_only" if len(contents) == 1 else "base_and_own_addons"
    )
    choice = SteamPurchaseSelection.from_catalog(catalog, product("sub", 900))
    assert choice.included_app_ids == contents


def test_conflicting_package_lists_remain_unverified() -> None:
    # Both blocks enumerate package1000, but disagree on the included application.
    raw = PACKAGE.replace("title_900", "title_1000")
    catalog = parse(page(raw + bundle() + bundle(701, members=(999, 101))))
    assert catalog.offers[0].membership == "unverified"
    with pytest.raises(ValueError):
        SteamPurchaseSelection.from_catalog(catalog, product("sub", 1000))
