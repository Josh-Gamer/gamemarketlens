"""Saved choice, missing observations and price fidelity in reader exports."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.publication.model import from_joint
from game_market_intel.publication.steam_purchase import purchase_text
from game_market_intel.research_reports.joint_report import JointReportExport

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW
    from test_joint_steam_purchase import purchase_report
else:
    from tests.unit.test_joint_game_evidence import NOW
    from tests.unit.test_joint_steam_purchase import purchase_report


@pytest.mark.parametrize(
    "include,missing", [(True, False), (True, True), (False, False)]
)
@pytest.mark.parametrize("package", [False, True])
def test_saved_choice_survives_reopen_and_pdf_without_inventing_price(
    include: bool, missing: bool, package: bool
) -> None:
    report = purchase_report(
        include=include, missing_price=missing, chosen=True, package_choice=package
    )
    raw = report.model_dump_json().encode()
    reopened = JointReportExport.model_validate_json(raw)
    choice = reopened.descriptor.scope.purchase_selection
    assert choice is not None
    assert choice.product.kind == ("sub" if package else "bundle")
    assert choice.product.product_id == (900 if package else 700)
    assert choice.base_app_id == 123456 and choice.relationship == (
        "author_selected_purchase_option"
    )
    assert "price_minor" not in choice.model_dump()
    assert "Selected purchase product" in reopened.markdown
    assert "does not establish equivalence" in reopened.markdown
    assert choice.product.canonical_url in reopened.markdown
    assert reopened.model_dump_json().encode() == raw
    publication = from_joint(raw, exported_at=NOW)
    pricing = next(s for s in publication.sections if s.key == "pricing_and_promotions")
    selected = next(b for b in pricing.blocks if b.label == "Selected purchase product")
    assert selected.url == choice.product.canonical_url
    assert "123456" in selected.text and "USD" not in selected.text
    text = " ".join(b.text for b in pricing.blocks)
    if not include:
        assert purchase_text("selection_price_missing") in text
        assert "USD" not in text
        assert reopened.steam_purchase is None
    elif missing:
        assert "Price unavailable" in text and "23.47 USD" not in text
        assert "14.99 USD" in text
    else:
        assert "23.47 USD" in text and "14.99 USD" in text


@pytest.mark.parametrize("case", ["base", "product", "members", "title"])
def test_saved_choice_conflict_cannot_be_reopened(case: str) -> None:
    data: dict[str, Any] = purchase_report(chosen=True).model_dump(mode="json")
    selected = data["descriptor"]["scope"]["purchase_selection"]
    if case == "base":
        selected["base_app_id"] = 101
    elif case == "product":
        selected["product"]["product_id"] = 701
    elif case == "members":
        selected["included_app_ids"] = [123456]
    else:
        selected["title"] = "Different purchase"
    with pytest.raises(ValueError):
        JointReportExport.model_validate_json(json.dumps(data))
