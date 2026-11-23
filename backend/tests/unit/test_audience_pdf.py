"""Audience PDF preserves paired independent sources and bounded exact evidence."""

from __future__ import annotations

import io
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from game_market_intel.publication import audience_layout, renderer
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.audience_language_layout import language_groups
from game_market_intel.publication.audience_layout import title
from game_market_intel.publication.commercial import (
    AUDIENCE_CHAPTER,
    PublicationCommercial,
)
from game_market_intel.publication.commercial_layout import field_label
from game_market_intel.publication.model import (
    MAX_AUDIENCE_PUBLICATION_CHARACTERS,
    MAX_PUBLICATION_CHARACTERS,
    Publication,
    PublicationLimit,
    from_joint,
)
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.text_budget import text_characters
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.igdb_language_support import project_igdb_languages
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_commercial_country_pdf import country_publication
    from test_commercial_pdf import publication
else:
    from tests.unit.test_commercial_country_pdf import country_publication
    from tests.unit.test_commercial_pdf import publication

FIXTURE = (
    Path(__file__).resolve().parents[3] / "frontend/src/test/audienceReportFixture.json"
)


def audience_publication(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage = "en",
    *,
    state: str = "available",
    dense: bool = False,
) -> Publication:
    raw, _ = publication(monkeypatch, language)
    base = country_publication(monkeypatch, language, {"US": 20.125, "CN": 0})
    assert base.commercial is not None
    commercial = base.commercial.model_dump(mode="json")
    slot = json.loads(FIXTURE.read_text(encoding="utf-8"))["commercial"]["audience"]
    slot["material"]["subjects"] = slot["material"]["subjects"][:1]
    subject = slot["material"]["subjects"][0]
    template = subject["coverage"]["rows"][0]
    rows = []
    if dense:
        for index in range(192):
            row = deepcopy(template)
            row.update(source_index=index, id=index + 1)
            row["language"] = {
                "id": index // 3 + 1,
                "name": f"Language {index // 3:02d} " + ("long name " * 7).rstrip(),
                "native_name": "本地语言名称" * 12,
            }
            row["language_support_type"] = {
                "id": index % 3 + 1,
                "name": ("Interface", "Subtitles", "Audio")[index % 3],
            }
            rows.append(row)
    else:
        for index, (identity, name, support) in enumerate(
            (
                (10, "English", "INTERFACE"),
                (10, "English", "Subtitles"),
                (11, "简体中文", "Interface"),
                (12, "Français", "Voice"),
            )
        ):
            row = deepcopy(template)
            row.update(source_index=index, id=index + 1)
            row["language"] = {
                "id": identity,
                "name": name,
                "native_name": name if identity == 10 else None,
            }
            row["language_support_type"] = {
                "id": index + 1,
                "name": support,
            }
            rows.append(row)
        row = deepcopy(template)
        row.update(source_index=4, id=5, game=999)
        rows.append(row)
    # The retained wire fixture has positions and ISO times; the source adapter
    # accepts supplier rows with integer Unix timestamps and assigns positions.
    for row in rows:
        row.pop("source_index")
        row["updated_at"] = int(datetime.fromisoformat(row["updated_at"]).timestamp())
    material = base.commercial.presentation.phases[0].material
    assert material is not None
    projected = project_igdb_languages(
        {"language_supports": rows},
        template["game"],
        material.completed_at,
    )
    # Source and coverage timestamps are the same retained source boundary.
    subject["source"]["retrieved_at"] = projected.retrieved_at.isoformat()
    subject["coverage"] = projected.model_dump(mode="json")
    subject["state"] = projected.state
    if state in {"withheld", "not_saved"}:
        subject.update(state=state, source=None, coverage=None)
    if state == "no_country":
        commercial["presentation"]["phases"] = [
            {"phase": "commercial_target", "state": "not_saved", "material": None}
        ]
    commercial["presentation"]["audience"] = slot
    return from_joint(
        raw,
        exported_at=datetime.fromisoformat(base.exported_at),
        presentation=presentation(raw, language),
        commercial=PublicationCommercial.model_validate_json(json.dumps(commercial)),
    )


def test_audience_text_capacity_is_bounded_without_expanding_legacy_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = audience_publication(monkeypatch)
    data = value.model_dump()
    data["scope"] += "x" * (
        MAX_AUDIENCE_PUBLICATION_CHARACTERS - text_characters(value, "en")
    )
    accepted = Publication.model_validate(data, strict=True)
    assert text_characters(accepted, "en") == MAX_AUDIENCE_PUBLICATION_CHARACTERS
    assert accepted.commercial == value.commercial
    assert Publication.model_validate_json(accepted.model_dump_json()) == accepted
    data["scope"] += "x"
    with pytest.raises(PublicationLimit):
        Publication.model_validate(data, strict=True)

    # A commercial report without audience selection keeps its old bound.
    legacy = country_publication(monkeypatch, countries={"US": 20})
    legacy_data = legacy.model_dump()
    legacy_data["scope"] += "x" * (
        MAX_PUBLICATION_CHARACTERS - text_characters(legacy, "en")
    )
    Publication.model_validate(legacy_data, strict=True)
    legacy_data["scope"] += "x"
    with pytest.raises(PublicationLimit):
        Publication.model_validate(legacy_data, strict=True)


def compact(reader: PdfReader) -> list[str]:
    return ["".join(page.extract_text().split()) for page in reader.pages]


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_audience_chapter_exact_relations_and_both_evidence_routes(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage,
    tmp_path: Path,
) -> None:
    value = audience_publication(monkeypatch, language)
    before = value.model_dump_json()

    # Leave enough room for the game title alone, but not its country table.
    def near_page_end(layout: renderer._Layout, section_id: str) -> None:
        if section_id == AUDIENCE_CHAPTER:
            layout.y = min(layout.y, renderer.BOTTOM + 240)
        audience_layout.section(layout, section_id)

    monkeypatch.setattr(renderer, "audience_section", near_page_end)
    data = render_pdf(value, AssetBundle())
    (tmp_path / f"audience-{language}.pdf").write_bytes(data)
    (tmp_path / f"audience-{language}.json").write_text(before, encoding="utf-8")
    reader = PdfReader(io.BytesIO(data))
    texts = compact(reader)
    text = "".join(texts)
    assert len(value.sections) == 16
    assert value.sections[3].key == "audience_context"
    assert "".join(title(language).split()) in texts[1]
    assert "20.125%" in text and "0.00%" in text
    country_page = next(page for page in texts if "20.13%" in page)
    assert value.commercial is not None
    audience = value.commercial.presentation.audience
    assert audience is not None and audience.material is not None
    source = audience.material.subjects[0].source
    assert source is not None
    game_title = "".join(source.title.split())
    country_caption = "".join(field_label("countryData", language).split())
    assert game_title + country_caption in country_page
    language_caption = {
        "en": "Listedlanguagesupport",
        "zh-CN": "已列出的语言支持",
        "zh-TW": "已列出的語言支援",
    }[language]
    first_language_page = next(
        page for page in texts if game_title + "·" + language_caption in page
    )
    assert "English" in first_language_page
    assert "Voice" in text and "INTERFACE" in text

    paired_label = {
        "en": "Name/nativename:English",
        "zh-CN": "名称／本地名称：English",
        "zh-TW": "名稱／本地名稱：English",
    }[language]
    assert paired_label in text
    assert "English·English" not in text
    assert "[L1]" in text and "/language_supports/4" in text
    assert all(f"/language_supports/{index}" in text for index in range(5))
    assert value.model_dump_json() == before
    destinations: list[str] = []
    for page in reader.pages:
        for ref in page.get("/Annots", []):
            link = ref.get_object()
            if "/Dest" in link:
                target = link["/Dest"][0]
                destinations.append(
                    next(
                        texts[i]
                        for i, p in enumerate(reader.pages)
                        if p.indirect_reference == target
                    )
                )
    assert any("[L1]" in p and "/language_supports/0" in p for p in destinations)
    assert any("/countryData" in p for p in destinations)
    assert any("".join(title(language).split()) in p for p in destinations)


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_linked_language_table_keeps_exact_unprintable_names_in_pdf_annotations(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage, tmp_path: Path
) -> None:
    data = audience_publication(monkeypatch, language).model_dump(mode="json")
    url = f"https://gamemarketlens.com/reports/{data['report_id']}#evidence"
    rows = data["commercial"]["presentation"]["audience"]["material"]["subjects"][0][
        "coverage"
    ]["rows"]
    for row in rows:
        identity = row["language"]
        if identity["id"] == 10:
            identity.update(name="Hebrew", native_name="עברית", locale="he-IL")
        elif identity["id"] == 11:
            identity.update(name=None, native_name="ไทย", locale=None)
    standalone = Publication.model_validate_json(json.dumps(data))
    with pytest.raises(ValueError, match="embedded font repertoire"):
        render_pdf(standalone)
    data["saved_evidence_url"] = url
    value = Publication.model_validate_json(json.dumps(data))
    before = value.model_dump_json()
    pdf = render_pdf(value)
    (tmp_path / f"language-spellings-{language}.pdf").write_bytes(pdf)
    reader = PdfReader(io.BytesIO(pdf))
    text = "".join(compact(reader))
    assert "Hebrew·he-IL" in text and "IGDB#11" in text and "Français" in text
    links = [
        ref.get_object()
        for page in reader.pages
        for ref in page.get("/Annots", [])
        if ref.get_object().get("/Contents")
        and ref.get_object().get("/A", {}).get("/URI") == url
    ]
    assert {str(link["/Contents"]) for link in links} >= {
        "Hebrew · עברית · he-IL",
        "ไทย",
    }
    assert value.model_dump_json() == before


@pytest.mark.parametrize("state", ["withheld", "not_saved", "no_country"])
def test_one_missing_source_does_not_suppress_independent_audience_data(
    monkeypatch: pytest.MonkeyPatch,
    state: str,
) -> None:
    value = audience_publication(monkeypatch, state=state)
    text = "".join(compact(PdfReader(io.BytesIO(render_pdf(value)))))
    if state == "no_country":
        assert "Voice" in text and "/language_supports/0" in text
        assert "Nousablesaveddistribution." in text and "20.13%" not in text
    else:
        assert "20.13%" in text and "/language_supports/" not in text
        assert "[L1]" not in text
        assert (
            "Languagematerialisnotavailableforthisreadinguseorretentionperiod."
            if state == "withheld"
            else "Nosavedlanguagecoverageisavailable."
        ) in text


def test_dense_language_table_repeats_header_and_keeps_every_exact_relation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    value = audience_publication(monkeypatch, dense=True)
    assert value.commercial is not None
    audience = value.commercial.presentation.audience
    assert audience is not None and audience.material is not None
    coverage = audience.material.subjects[0].coverage
    assert coverage is not None and len(language_groups(coverage)) == 64
    raw = render_pdf(value)
    (tmp_path / "audience-dense.pdf").write_bytes(raw)
    reader = PdfReader(io.BytesIO(raw))
    texts = compact(reader)
    text = "".join(texts)
    assert "Overview:first24of64languages,insourceorder,notaranking." in text
    assert all(f"/language_supports/{index}" in text for index in range(192))
    assert "Language63longname" in text  # Beyond the overview, still in the appendix.
    body_pages = [
        page
        for page in texts
        if "Language00longname" in page or "Language63longname" in page
    ]
    assert any("InterfaceSubtitlesAudio" in page for page in body_pages)
    table_pages = [
        page
        for page in texts
        if "本地语言名称" in page and "/language_supports/" not in page
    ]
    assert len(table_pages) > 1
    assert all("InterfaceSubtitlesAudio" in page for page in table_pages)
    source = audience.material.subjects[0].source
    assert source is not None
    continuation = "".join(source.title.split()) + "·Languagesupport"
    assert all(continuation in page for page in table_pages[1:])
    assert all(
        page.count("Sourcesupporttype:")
        == page.count("Sourceentryupdated:")
        == page.count("/language_supports/")
        for page in texts
    )
    for page in reader.pages:

        def position(
            fragment: str,
            cm: list[float],
            tm: list[float],
            font: Any,
            size: float,
        ) -> None:
            if fragment.strip():
                assert 0 <= tm[4] < float(page.mediabox.width)
                assert 0 <= tm[5] < float(page.mediabox.height)

        page.extract_text(visitor_text=position)
