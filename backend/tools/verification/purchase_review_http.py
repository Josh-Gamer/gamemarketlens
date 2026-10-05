"""Synthetic package/bundle review over actual protected HTTP and saved PG."""

from __future__ import annotations

import json
from html import escape

from game_market_intel.publication.model import from_joint
from tests.unit.test_steam_purchase import PACKAGE, bundle
from tools.verification.edition_base_http import EditionFixtures
from tools.verification.research_trial_http import PREPARE


class PurchaseFixtures(EditionFixtures):
    def __init__(self):
        super().__init__()
        base = self.store.app_id
        package_data = escape(
            json.dumps(
                {
                    "m_bMustPurchaseAsSet": 0,
                    "m_rgItems": [
                        {"m_nPackageID": 900, "m_rgIncludedAppIDs": [base, 101, 102]}
                    ],
                }
            ),
            quote=True,
        )
        deluxe = bundle(members=(base, 101, 102))
        start = deluxe.index('data-ds-bundle-data="') + len('data-ds-bundle-data="')
        end = deluxe.index('"', start)
        deluxe = deluxe[:start] + package_data + deluxe[end:]
        self.store.html = self.store.html.replace(
            "</head>",
            '<meta itemprop="priceCurrency" content="USD"></head>',
        ).replace(
            "</body>",
            PACKAGE
            + deluxe
            + bundle(701, members=(base, 999))
            + "".join(
                '<a class="game_area_dlc_row" '
                f'href="https://store.steampowered.com/app/{key}/">Add-on</a>'
                for key in (101, 102)
            )
            + "</body>",
        )


async def verify_review(client, post, headers, fixture, model, identity):
    def body(stage, product, reviewed=None):
        result = dict(
            action="review_purchase",
            stage=stage,
            selection=identity["selection"],
            product=product,
        )
        if reviewed is not None:
            result["reviewed"] = reviewed
        return result

    before = len(fixture.requests)
    denied = await post(PREPARE, body("inspect", None), 1)
    assert denied.status_code != 200 and len(fixture.requests) == before
    no_csrf = {k: v for k, v in headers[0].items() if k != "X-GMI-CSRF"}
    denied = await client.post(PREPARE, json=body("inspect", None), headers=no_csrf)
    assert denied.status_code == 403 and len(fixture.requests) == before
    for product in (
        dict(kind="bundle", product_id=701),
        dict(kind="sub", product_id=700),
    ):
        result = await post(PREPARE, body("inspect", product))
        assert result.status_code == 200, result.text
        assert result.json()["data"]["reviewed"] is None
    for kind, key in (("sub", 900), ("bundle", 700)):
        product = dict(kind=kind, product_id=key)
        inspected = await post(PREPARE, body("inspect", product))
        assert inspected.status_code == 200, inspected.text
        review = inspected.json()["data"]["reviewed"]
        assert review["included_app_ids"] == [101, 102, fixture.store.app_id]
        old_selection = identity["selection"]
        confirmed = await post(PREPARE, body("confirm", product, review))
        assert confirmed.status_code == 200, confirmed.text
        revised = confirmed.json()["data"]
        assert revised["selection"]["igdb_id"] == 200
        assert (
            revised["steam_candidate"]["binding"]
            == identity["steam_candidate"]["binding"]
        )
        assert revised["edition_base"] == identity["edition_base"]
        assert revised["purchase_selection"]["product"] == product
        assert "price_minor" not in revised["purchase_selection"]
        identity = revised
        count = len(fixture.requests)
        # Earlier manifests remain valid for other tabs. A revision never
        # admitted for this owner must fail before any source request.
        unknown = body("inspect", None)
        unknown["selection"] = old_selection | {
            "research_object_revision": old_selection["research_object_revision"]
            + 1_000_000
        }
        rejected = await post(PREPARE, unknown)
        assert rejected.status_code != 200 and len(fixture.requests) == count
    assert not model.requests
    assert all(
        stream == "steam_store"
        and method == "GET"
        and path == f"/app/{fixture.store.app_id}/"
        for stream, method, path in fixture.requests[before:]
    )
    return identity


def verify_export(report, fixture, *, missing=False):
    selected = report.descriptor.scope.purchase_selection
    assert selected.product.kind == "bundle" and selected.product.product_id == 700
    assert selected.base_app_id == fixture.store.app_id
    catalog = report.steam_purchase.catalog
    bundle_offer = next(
        o
        for o in catalog.offers
        if o.product.kind == "bundle" and o.product.product_id == 700
    )
    assert bundle_offer.price_minor == (None if missing else 2347)
    assert bundle_offer.currency == (None if missing else "USD")
    assert report.pricing.binding.igdb_id == 1950
    publication = from_joint(
        report.model_dump_json().encode(), exported_at=report.report.generated_at
    )
    pricing = next(s for s in publication.sections if s.key == "pricing_and_promotions")
    assert pricing.blocks[0].text.startswith(
        "Price-comparison data describes the base game"
    )
    assert any(
        b.label == "Selected purchase product" and "/bundle/700/" in b.url
        for b in pricing.blocks
        if b.url
    )
    assert ("23.47 USD" in report.markdown) is not missing
    if missing:
        assert "Price unavailable" in report.markdown
