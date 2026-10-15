"""Reader citations resolve exactly; review notes keep their AI attribution."""

from __future__ import annotations

import io
import re
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import BOTTOM, WIDTH, M, _Layout, render_pdf
from game_market_intel.publication.strategy import _references
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_strategy_core import NOW
else:
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_numbered_citations_resolve_to_exact_appendix_and_ai_notes(
    language: ReportLanguage,
) -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    publication = from_joint(
        raw, exported_at=NOW, presentation=presentation(raw, language), strategy=reader
    )
    before = reader.model_dump_json()
    pdf = PdfReader(io.BytesIO(render_pdf(publication, AssetBundle())))
    texts = [page.extract_text() for page in pdf.pages]
    page_ids = {
        page.indirect_reference.idnum: i
        for i, page in enumerate(pdf.pages)
        if page.indirect_reference is not None
    }
    matched: set[int] = set()
    inline = False
    reviews = 0
    prefix, suffix = {
        "en": ("(AI independent review: ", ")"),
        "zh-CN": ("（AI 独立审查：", "）"),
        "zh-TW": ("（AI 獨立審查：", "）"),
    }[language]
    for page in pdf.pages:
        citations: list[tuple[int, float, float]] = []
        color: tuple[float, ...] = ()
        text_rows: dict[float, list[tuple[str, tuple[float, ...]]]] = {}

        def operator(
            op: bytes, args: list[Any], cm: list[float], tm: list[float]
        ) -> None:
            nonlocal color
            if op == b"rg":
                color = tuple(float(v) for v in args)

        def text(
            value: str, cm: list[float], tm: list[float], font: Any, size: float
        ) -> None:
            match = re.fullmatch(r"\[(\d+)\]", value.strip())
            if match:
                citations.append((int(match[1]), tm[4], tm[5]))
            if value.strip():
                text_rows.setdefault(round(tm[5], 3), []).append((value, color))

        page.extract_text(visitor_operand_before=operator, visitor_text=text)
        for fragments in text_rows.values():
            joined = "".join("".join(value for value, _ in fragments).split())
            if "".join(prefix.split()) in joined:
                reviews += 1
                for _, note_color in fragments:
                    assert note_color == pytest.approx(
                        (83 / 255, 106 / 255, 121 / 255), abs=1e-6
                    )
        for first, second in zip(citations, citations[1:]):
            if first[2] == second[2] and first[1] < second[1]:
                inline = True
        for number, x, y in citations:
            evidence = reader.evidence[number - 1]
            links = [
                a.get_object()
                for a in page.get("/Annots", [])
                if a.get_object().get("/Dest") is not None
                and abs(float(a.get_object()["/Rect"][0]) - x) < 0.01
                and abs(float(a.get_object()["/Rect"][1]) - (y - 2)) < 0.01
            ]
            assert len(links) == 1
            dest = links[0]["/Dest"]
            target_text = texts[page_ids[dest[0].idnum]]
            assert "Evidence ID: " + evidence.evidence_id in target_text
            subject = next(
                s for s in reader.scope.subjects if s.subject_id == evidence.subject_id
            )
            assert f"[{number}] " + subject.title in target_text
            matched.add(number)
    assert inline and matched and reviews > 0
    compact = "".join("".join(texts).split())
    for row in reader.findings:
        assert (
            "".join((prefix + row.review.reason.read(language) + suffix).split())
            in compact
        )
    # The exact identifiers are retained as provenance, never body citation labels.
    assert not re.search(r"\[e-[^\]]+\]", "".join(texts))
    assert reader.model_dump_json() == before


def test_many_inline_references_wrap_paginate_and_reuse_numbers() -> None:
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    keys = tuple("synthetic-evidence-" + str(i) for i in range(90))
    layout.strategy_citations = {key: str(i) for i, key in enumerate(keys, 1)}
    layout.new_page()
    layout.y = BOTTOM + 19
    _references(layout, keys + (keys[0],))
    for key in keys:
        layout.anchor("strategy-" + key)
    layout.canvas.save()
    pdf = PdfReader(io.BytesIO(layout.out.getvalue()))
    assert len(pdf.pages) >= 2
    labels: list[str] = []
    for page in pdf.pages:
        for annotation in page.get("/Annots", []):
            if annotation.get_object().get("/Dest") is None:
                continue
            rect = annotation.get_object()["/Rect"]
            assert M <= float(rect[0]) < float(rect[2]) <= M + WIDTH
            assert float(rect[1]) >= BOTTOM

        def text(
            value: str, cm: list[float], tm: list[float], font: Any, size: float
        ) -> None:
            if re.fullmatch(r"\[\d+\]", value.strip()):
                labels.append(value.strip())

        page.extract_text(visitor_text=text)
    assert labels == [f"[{i}]" for i in range(1, 91)] + ["[1]"]
