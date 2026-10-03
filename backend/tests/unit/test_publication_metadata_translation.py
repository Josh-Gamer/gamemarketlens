"""Nondate Wikidata metadata is readable without changing saved translation units."""

from __future__ import annotations

import io
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
import pytest
from pypdf import PdfReader

from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.reader import reader_text
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.publication.wikidata_metadata import metadata_items
from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    from test_private_source_failures import run
    from test_publication_evidence_translation import localized
    from test_wikidata_statement_context import ContextFixtures, payload
else:
    from tests.unit.test_private_source_failures import run
    from tests.unit.test_publication_evidence_translation import localized
    from tests.unit.test_wikidata_statement_context import ContextFixtures, payload


class MetadataFixtures(ContextFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        original = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await original.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                data = response.json()
                source = payload()["entities"]["Q42"]["claims"]
                claims = data["entities"]["Q42"]["claims"]
                for prop in ("P178", "P123", "P400", "P136", "P179", "P404"):
                    claims[prop] = source[prop]
                    claims[prop][0]["qualifiers"] = source["P577"][0]["qualifiers"]
                    claims[prop][0]["references"] = source["P577"][0]["references"]
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)


@pytest.fixture(scope="module")
def original() -> JointReportExport:
    value, _, _ = run(MetadataFixtures())
    assert isinstance(value, JointReportExport)
    return value


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
def test_context_metadata_has_localized_labels_and_exact_appendix_destinations(
    original: JointReportExport,
    language: ReportLanguage,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, presentation = localized(original.model_dump_json().encode(), language)
    saved = JointReportExport.model_validate_json(raw)
    view = saved.model_copy(update={"presentation": presentation})
    publication = from_joint(raw, exported_at=NOW, presentation=presentation)
    matched = [
        (f, metadata_items(saved, f, language=language))
        for f in saved.report.structured_facts
    ]
    matched = [(f, text) for f, text in matched if text is not None]
    assert len(matched) == 4
    anchors: dict[str, tuple[int, float]] = {}
    draw_anchor = _Layout.anchor

    def record(
        self: _Layout, key: str, title: str | None = None, level: int = 0
    ) -> None:
        if key not in self.anchors:
            anchors[key] = (self.page - 1, self.y + 15)
        draw_anchor(self, key, title, level)

    monkeypatch.setattr(_Layout, "anchor", record)
    data = render_pdf(publication)
    (tmp_path / f"metadata-{language}.pdf").write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    pages = {
        p.indirect_reference.idnum: i
        for i, p in enumerate(pdf.pages)
        if p.indirect_reference is not None
    }
    compact = "".join("".join(p.extract_text().split()) for p in pdf.pages)
    for fact, text in matched:
        assert text is not None
        assert "Wikidata statement context" not in text
        assert evidence_text(language, "metadata_context_note") in text
        assert reader_text(view, fact) == text
        assert reader_text(view, fact, exact=True) == fact.statement
        assert reader_text(saved, fact) == fact.statement
        blocks = [
            b
            for s in publication.sections
            for b in s.blocks
            if fact.fact_id in b.references
        ]
        assert blocks and all(
            b.text == text and b.original_reference is None for b in blocks
        )
        assert fact.fact_id not in {t.unit_id for t in presentation.translations}
        appendix = next(f for f in publication.facts if f.key == fact.fact_id)
        assert appendix.text == fact.statement and not appendix.translation_claims
        assert compact.count("".join(fact.statement.split())) == 1
        target_page, target_y = anchors[fact.fact_id]
        assert any(
            i < anchors["sources"][0]
            and pages[destination[0].idnum] == target_page
            and abs(float(destination[3]) - target_y) < 0.01
            for i, page in enumerate(pdf.pages)
            for ref in page.get("/Annots", [])
            if (destination := ref.get_object().get("/Dest")) is not None
        )
    assert raw == saved.model_dump_json().encode()


def test_metadata_needs_exact_owner_and_discloses_unknown_context(
    original: JointReportExport,
) -> None:
    fact = next(
        f
        for f in original.report.structured_facts
        if metadata_items(original, f, language="zh-CN")
    )
    for changes in (
        {"statement": fact.statement + " "},
        {"locator": "/platforms"},
        {"stream": "igdb"},
        {"kind": "player_text"},
    ):
        changed = fact.model_copy(update=changes)
        assert metadata_items(original, changed, language="zh-CN") is None
    projection = original.wikidata_projection
    assert projection is not None
    without = original.model_copy(update={"wikidata_projection": None})
    assert metadata_items(without, fact, language="zh-CN") is None
    other = replace(
        projection,
        developers=(),
        publishers=(),
        platforms=(),
        genres=(),
        series=(),
        game_modes=(),
    )
    changed_report = original.model_copy(update={"wikidata_projection": other})
    assert metadata_items(changed_report, fact, language="zh-CN") is None
    raw, presentation = localized(original.model_dump_json().encode(), "zh-CN")
    view = JointReportExport.model_validate_json(raw).model_copy(
        update={"presentation": presentation}
    )
    unknown = fact.model_copy(update={"statement": "Unrecognized retained context."})
    assert reader_text(view, unknown) == evidence_text(
        "zh-CN", "original_metadata_in_appendix"
    )
    assert reader_text(view, unknown, exact=True) == unknown.statement
