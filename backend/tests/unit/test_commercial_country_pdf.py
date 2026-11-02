"""Country PDF reading and linked exact values from a synthetic v2 projection."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.commercial_layout import field_label
from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_commercial_pdf import publication
    from test_gamalytic_country_semantics import country_phase
    from test_gamalytic_presentation import FIELDS, saved, view
else:
    from tests.unit.test_commercial_pdf import publication
    from tests.unit.test_gamalytic_country_semantics import country_phase
    from tests.unit.test_gamalytic_presentation import FIELDS, saved, view


def country_publication(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage = "en",
    countries: object = None,
) -> Publication:
    _, base = publication(monkeypatch, language)
    result = saved(
        phase_binding=country_phase(), fields={**FIELDS, "countryData": countries}
    )
    projection = view(result, "pdf")
    data = base.model_dump(mode="json")
    # Presentation-only fixture; this is not an owned-read or collection proof.
    data["commercial"]["presentation"]["phases"] = [
        {
            "phase": "commercial_target",
            "state": "saved",
            "material": projection.model_dump(mode="json"),
        }
    ]
    return Publication.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_country_pdf_preserves_shares_bounds_and_exact_link_target(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage, tmp_path: Path
) -> None:
    countries = {
        "us": 20.125,
        "CN": 0,
        "JP": 9,
        "GB": 8,
        "DE": 7,
        "FR": 6,
        "CA": 5,
        "AU": 4,
        "BR": 3,
        "KR": 2,
    }
    value = country_publication(monkeypatch, language, countries)
    before = value.model_dump_json()
    raw = render_pdf(value, AssetBundle())
    (tmp_path / f"country-{language}.pdf").write_bytes(raw)
    reader = PdfReader(io.BytesIO(raw))
    texts = ["".join(p.extract_text().split()) for p in reader.pages]
    title = "".join(field_label("countryData", language).split())
    country_pages = [part for part in texts if title in part]
    assert len(country_pages) == 2
    # No orphaned heading; bounded ten-row tables stay with their exact heading.
    assert all("us" in part and "KR" in part for part in country_pages)
    assert "20.13%" in country_pages[0] and "20.125%" in country_pages[1]
    assert "0.00%" in country_pages[0] and "0%" in country_pages[1]
    assert "/countryData" in country_pages[1]
    assert all("100%" in part for part in country_pages)
    assert value.model_dump_json() == before
    assert value.commercial is not None
    for page in reader.pages:
        for annotation in page.get("/Annots", []):
            dest = annotation.get_object().get("/Dest")
            if dest and title in "".join(page.extract_text().split()):
                assert dest[0].idnum in {
                    p.indirect_reference.idnum
                    for p in reader.pages
                    if p.indirect_reference is not None
                }
    (tmp_path / f"country-{language}.json").write_text(
        value.model_dump_json(), encoding="utf-8"
    )


@pytest.mark.parametrize(
    "countries,phrase",
    [
        (None, "Thissnapshotcontainsnocountrydistribution."),
        ({}, "Thissnapshotcontainsnocountrydistribution."),
        ({"US": 80, "CN": 40}, "Thesuppliedcountrydistributioncouldnotbeused."),
        ({"US": 20, "CN": None}, "Excludedcountryentries:1"),
    ],
)
def test_country_gap_keeps_other_material_readable(
    monkeypatch: pytest.MonkeyPatch, countries: object, phrase: str
) -> None:
    value = country_publication(monkeypatch, countries=countries)
    reader = PdfReader(io.BytesIO(render_pdf(value, AssetBundle())))
    text = "".join("".join(p.extract_text().split()) for p in reader.pages)
    assert phrase in text and "Estimatedcopiessold:12copies" in text
    assert "/copiesSold" in text and "/countryData" in text


@pytest.mark.parametrize("change", ["source", "duplicate", "unavailable", "coverage"])
def test_country_publication_refuses_unbound_projection(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    value = country_publication(monkeypatch, countries={"US": 20})
    data = value.model_dump(mode="json")
    subject = data["commercial"]["presentation"]["phases"][0]["material"]["subjects"][0]
    if change == "source":
        subject["countries"]["source_id"] = "s-gamalytic-999"
    elif change == "duplicate":
        subject["countries"]["evidence_id"] = subject["metrics"][0]["evidence_id"]
    elif change == "unavailable":
        subject["state"] = "withheld"
        subject["reason"] = "purpose_withheld"
    else:
        subject["field_gaps"].append({"field": "countryData", "reason": "null"})
    expected = (
        "Commercial evidence source or identity differs"
        if change in ("source", "duplicate")
        else "Unavailable commercial material has content"
        if change == "unavailable"
        else "Commercial field coverage differs"
    )
    with pytest.raises(ValueError, match=expected):
        Publication.model_validate_json(json.dumps(data))
