"""Steam purchase facts survive save/reopen with exact source ownership."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointDescriptor,
    SourceOutcome,
)
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import synthesize_joint
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.sources.steam_store_html import project_steam_store_html

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, Model, scope
    from test_steam_purchase import PACKAGE, bundle, page
else:
    from tests.unit.test_joint_game_evidence import NOW, Model, scope
    from tests.unit.test_steam_purchase import PACKAGE, bundle, page


def purchase_report(
    *,
    include: bool = True,
    missing_price: bool = False,
    chosen: bool = False,
    package_choice: bool = False,
) -> JointReportExport:
    deluxe = bundle(members=(123456, 101, 102), price="" if missing_price else "2347")
    if package_choice:
        old = "&quot;m_nPackageID&quot;: 1000"
        assert deluxe.count(old) == 1
        deluxe = deluxe.replace(old, "&quot;m_nPackageID&quot;: 900", 1)
    html = (
        page(PACKAGE + deluxe)
        .replace("app/100/", "app/123456/")
        .replace(
            "</body>",
            '<div class="apphub_AppName">Clockwork Orchard</div>'
            '<div class="game_description_snippet">An orchard adventure.</div>'
            '<div id="game_area_description"><h2>About This Game</h2>'
            "<p>Explore the clockwork gardens.</p></div></body>",
        )
        .replace(
            "</head>",
            '<meta property="og:url" content="https://store.steampowered.com/app/123456/">'
            "</head>",
        )
    )
    selected = scope(("steam_store",))
    if chosen:
        prepared = project_steam_store_html(
            html,
            steam_app_id=123456,
            expected_title="Clockwork Orchard",
            retrieved_at=NOW,
            include_purchase_options=True,
        ).purchase_options
        assert prepared is not None
        selected = selected.model_copy(
            update={
                "purchase_selection": SteamPurchaseSelection.from_catalog(
                    prepared, prepared.offers[0 if package_choice else 1].product
                )
            }
        )
    projection = project_steam_store_html(
        html,
        steam_app_id=123456,
        expected_title="Clockwork Orchard",
        retrieved_at=NOW,
        include_purchase_options=include,
    )
    source = project_joint_source(
        selected, "steam_store", projection, selected.use_versions[0], synthetic=True
    )
    outcomes = tuple(
        SourceOutcome(
            stream=stream,
            requested=stream == "steam_store",
            disposition="acquired" if stream == "steam_store" else "excluded",
            coverage="complete" if stream == "steam_store" else None,
            reason="substantive_evidence"
            if stream == "steam_store"
            else "not_requested",
            attempt_at=NOW if stream == "steam_store" else None,
            started_at=NOW if stream == "steam_store" else None,
            ended_at=NOW if stream == "steam_store" else None,
            supplier_observed_at=None,
            supplier_updated_at=None,
            attempt_count=int(stream == "steam_store"),
            authorized_dispatch_count=int(stream == "steam_store"),
            observed_response_count=int(stream == "steam_store"),
            received_count=None,
            excluded_count=None,
            retained_count=None,
            binding_reference=None,
            use_grant_reference=None,
            limitations=(),
        )
        for stream in STREAMS
    )
    model = Model()
    result = synthesize_joint(
        JointDescriptor(scope=selected),
        (source,),
        outcomes,
        run_id=UUID(int=321),
        generated_at=NOW,
        client=model,
        model="synthetic-model",
        provider="mock",
        before_stage=lambda: None,
    )
    assert len(model.calls) == 2
    return result


def test_purchase_prices_are_saved_under_their_own_product_identity() -> None:
    report = purchase_report()
    assert report.steam_purchase is not None
    catalog = report.steam_purchase.catalog
    assert [(o.product.kind, o.product.product_id) for o in catalog.offers] == [
        ("sub", 900),
        ("bundle", 700),
    ]
    assert catalog.country is None
    assert "23.47 USD" in report.markdown
    assert "14.99 USD" in report.markdown
    assert (
        len([f for f in report.report.structured_facts if f.kind == "steam_offer"]) == 2
    )
    assert JointReportExport.model_validate_json(report.model_dump_json()) == report


def test_legacy_report_omits_optional_purchase_original() -> None:
    report = purchase_report(include=False)
    assert "steam_purchase" not in report.model_dump(mode="json")
    assert all(f.kind != "steam_offer" for f in report.report.structured_facts)
    assert JointReportExport.model_validate_json(report.model_dump_json()) == report


def test_missing_price_does_not_become_zero_or_copy_base_price() -> None:
    report = purchase_report(missing_price=True)
    assert report.steam_purchase
    deluxe = report.steam_purchase.catalog.offers[1]
    assert deluxe.price_minor is None and deluxe.currency is None
    assert "Price unavailable" in report.markdown


@pytest.mark.parametrize(
    "mutation",
    [
        "price",
        "product",
        "members",
        "base",
        "time",
        "text",
        "drop_original",
        "drop_fact",
    ],
)
def test_saved_purchase_evidence_cannot_drift(mutation: str) -> None:
    data: dict[str, Any] = purchase_report().model_dump(mode="json")
    original = data["steam_purchase"]
    if mutation == "price":
        original["catalog"]["offers"][1]["price_minor"] = 1
    elif mutation == "product":
        original["catalog"]["offers"][1]["product"]["kind"] = "sub"
    elif mutation == "members":
        original["catalog"]["own_addon_app_ids"] = []
    elif mutation == "base":
        original["catalog"]["base_app_id"] = 9
    elif mutation == "time":
        original["catalog"]["observed_at"] = "2026-09-24T07:00:00Z"
    elif mutation == "text":
        original["short_description"] = "A different retained original."
    elif mutation == "drop_original":
        data.pop("steam_purchase")
    else:
        data["report"]["structured_facts"].pop()
    with pytest.raises((ValueError, ValidationError)):
        JointReportExport.model_validate_json(json.dumps(data))
