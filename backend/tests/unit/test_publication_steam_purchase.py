"""Purchase cards retain product attribution and originals in every PDF language."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.steam_purchase import _COPY, purchase_catalog_note
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW
    from test_joint_steam_purchase import purchase_report
else:
    from tests.unit.test_joint_game_evidence import NOW
    from tests.unit.test_joint_steam_purchase import purchase_report


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_purchase_pdf_keeps_price_product_links_and_fact_references(
    language: ReportLanguage,
) -> None:
    report = purchase_report()
    raw = report.model_dump_json().encode()
    original_hash = hashlib.sha256(raw).hexdigest()
    units = translation_sources(
        report.report.structured_facts,
        report.report.report_claims,
        report.critic_evidence,
    )
    # Synthetic presentation exercises localized product labels, not model quality.
    presentation = JointReportPresentation(
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=unit.unit_id,
                original_sha256=unit.sha256,
                text=unit.original,
            )
            for unit in units
            if unit.model_eligible
        ),
        untranslated_unit_ids=tuple(u.unit_id for u in units if not u.model_eligible),
        coverage="complete" if all(u.model_eligible for u in units) else "partial",
    )
    publication = from_joint(raw, exported_at=NOW, presentation=presentation)
    prices = next(s for s in publication.sections if s.key == "pricing_and_promotions")
    products = [b for b in prices.blocks if b.url and "steampowered" in b.url]
    assert len(products) == 2
    assert products[0].url == "https://store.steampowered.com/sub/900/"
    assert products[1].url == "https://store.steampowered.com/bundle/700/"
    assert "14.99 USD" in products[0].text and "23.47 USD" in products[1].text
    assert report.steam_purchase
    assert prices.blocks[0].text == purchase_catalog_note(
        report.steam_purchase.catalog, language
    )
    facts = {
        f.fact_id for f in report.report.structured_facts if f.kind == "steam_offer"
    }
    assert {key for b in products for key in b.references if key in facts} == facts
    assert all("price_minor" not in b.text for b in products)
    originals = [f.text for f in publication.facts if f.key in facts]
    assert any('"price_minor":2347' in text for text in originals)
    assert hashlib.sha256(raw).hexdigest() == original_hash
    assert publication.coverage == "limited"
    reader = PdfReader(io.BytesIO(render_pdf(publication, AssetBundle())))
    cover = reader.pages[0].extract_text()
    assert {"en": "limited", "zh-CN": "有限覆盖", "zh-TW": "有限涵蓋"}[
        language
    ] in cover
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "14.99 USD" in text and "23.47 USD" in text


def test_web_fixture_and_application_copy_match_pdf_authority() -> None:
    root = Path(__file__).resolve().parents[3]
    expected = purchase_report().model_dump(mode="json")
    assert (
        json.loads(
            (root / "frontend/src/test/steam-purchase-report.json").read_text("utf-8")
        )
        == expected
    )
    assert json.loads(
        (root / "frontend/src/presentation/steamPurchaseCopy.json").read_text("utf-8")
    ) == {key: list(values) for key, values in _COPY.items()}
