"""PDF price display is rounded independently of immutable source evidence."""

from __future__ import annotations

import hashlib
from decimal import Decimal

import pytest

from game_market_intel.publication.model import _money_label, from_joint
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.publication_fixtures import NOW, canonical


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("0", "USD 0.00"),
        ("19.9", "USD 19.90"),
        ("1.005", "USD 1.01"),
        ("89.123456789012", "USD 89.12"),
        ("999999999.995", "USD 1000000000.00"),
    ],
)
def test_money_display_uses_exact_decimal_rounding(source: str, expected: str) -> None:
    amount = Decimal(source)
    assert _money_label(amount, "USD") == expected
    assert str(amount) == source


def test_pdf_prices_and_offer_facts_keep_original_precision_in_canonical() -> None:
    data = canonical("rich-artwork")
    before = hashlib.sha256(data).hexdigest()
    saved = JointReportExport.model_validate_json(data)
    publication = from_joint(data, exported_at=NOW)
    assert any(metric.value == "USD 89.12" for metric in publication.metrics)
    prices = next(s for s in publication.sections if s.key == "pricing_and_promotions")
    offer_ids = {f.fact_id for f in saved.report.structured_facts if f.kind == "offer"}
    offers = [b for b in prices.blocks if offer_ids.intersection(b.references)]
    assert len(offers) == 2
    assert {b.label for b in offers} == {"Steam / observation", "GOG / observation"}
    assert all("Offer: USD 89.12; regular: USD 100.00;" in b.text for b in offers)
    assert all(
        "Country: US." in b.text and "Supplier observed:" in b.text for b in offers
    )
    mapped = {key for b in offers for key in b.references if key in offer_ids}
    assert mapped == offer_ids
    shown = [f.text for f in publication.facts if f.key in offer_ids]
    assert len(shown) == 2
    assert all("Exact price: 89.123456789012 USD;" in text for text in shown)
    assert all("amountInt / regular amountInt: 7 / 3;" in text for text in shown)
    assert saved.pricing is not None
    assert str(saved.pricing.offers[0].price.amount) == "89.123456789012"
    assert hashlib.sha256(data).hexdigest() == before
    assert JointReportExport.model_validate_json(data) == saved
