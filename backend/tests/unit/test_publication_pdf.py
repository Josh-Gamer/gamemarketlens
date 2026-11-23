"""Derived PDF content, bytes, image transport and process resource boundaries."""

from __future__ import annotations

import hashlib
import io
import threading
from datetime import timedelta
from typing import Any

import httpx
import psutil  # type: ignore[import-untyped]
import pytest
from pypdf import PdfReader
from pypdf.generic import DictionaryObject

from game_market_intel.publication.assets import (
    AssetUnavailable,
    IgdbPresentationAssets,
    image_url,
    safe_image,
    select_candidates,
)
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.engine import (
    PdfBusy,
    PdfCancelled,
    PdfEngine,
    PdfUnavailable,
    isolated_render,
)
from game_market_intel.publication.model import from_joint, public_link
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.joint_contract import JOINT_SECTIONS
from game_market_intel.research_reports.joint_report import (
    JointReportExport,
    render_joint_markdown,
)
from tools.verification.publication_fixtures import BASIS, NOW, canonical, prepared


def test_isolated_pdf_preserves_feedback_pictographs_in_text_and_links() -> None:
    publication, assets = prepared("rich-artwork")
    feedback = "玩家反馈 👍 / Player feedback 👎 / 🌙 🖐\ufe0f 🖐\ufe0e"
    fact = publication.facts[0].model_copy(update={"text": feedback})
    publication = publication.model_copy(
        update={"facts": (fact, *publication.facts[1:])}
    )
    pdf = isolated_render(publication, assets, threading.Event(), timeout=16)
    reader = PdfReader(io.BytesIO(pdf))
    matching = [page for page in reader.pages if feedback in page.extract_text()]
    assert len(matching) == 1
    assert matching[0]["/Annots"]
    assert publication.facts[0].text == feedback


@pytest.mark.parametrize(
    "case",
    [
        "rich-artwork",
        "partial-cover",
        "bilingual-no-image",
    ],
)
def test_complete_selectable_embedded_linked_and_repeatable(case: str) -> None:
    original = canonical(case)
    publication, assets = prepared(case, original=original)
    first = render_pdf(publication, assets)
    assert render_pdf(publication, assets) == first
    reader = PdfReader(io.BytesIO(first))
    text = "\n".join(page.extract_text() for page in reader.pages)
    body_parts: list[str] = []

    def body_text(
        fragment: str,
        cm: list[float],
        tm: list[float],
        font: Any,
        size: float,
    ) -> None:
        # Page furniture is independently asserted above/below; it is not
        # intervening research text when a saved statement spans two pages.
        if 45 < tm[5] < 798:
            body_parts.append(fragment)

    for page in reader.pages:
        page.extract_text(visitor_text=body_text)
    body = " ".join("".join(body_parts).split())
    assert "GameMarketLens" in text and "Synthetic demonstration" in text
    assert "\u5408\u6210\u6837\u672c" in text
    assert tuple(s.key for s in publication.sections) == JOINT_SECTIONS
    for section in publication.sections:
        assert section.title in text
        if section.limitation:
            assert " ".join(section.limitation.split()) in body
    for fact in publication.facts:
        assert fact.key in text and fact.source in text
    assert publication.canonical_sha256 in text
    saved = JointReportExport.model_validate_json(original, strict=True)
    compact_body = "".join(body.split())
    saved_facts = {fact.fact_id: fact for fact in saved.report.structured_facts}
    for claim in saved.report.report_claims:
        assert claim.claim_id in text
        assert claim.classification in text
        saved_fact = saved_facts[claim.fact_ids[0]]
        if claim.classification == "analysis_inference" or saved_fact.kind not in {
            "critic_entry",
            "critic_metric",
            "offer",
        }:
            assert "".join(claim.statement.split()) in compact_body
        for key in claim.fact_ids:
            assert key in text
    for section in publication.sections:
        for block in section.blocks:
            assert "".join(block.text.split()) in compact_body
    for fact in publication.facts:
        assert "".join(fact.text.split()) in compact_body
    page_ids = {
        page.indirect_reference.idnum
        for page in reader.pages
        if page.indirect_reference is not None
    }
    internal_links = 0
    for page in reader.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if destination := annotation.get("/Dest"):
                assert destination[0].idnum in page_ids
                internal_links += 1
    assert internal_links >= len(publication.claims) + len(publication.facts) + 14
    assert "gamemarketlens-brand-v2" in text
    assert "gamemarketlens-joint-a4-v43" in text
    assert "GameMarketLens" in reader.pages[0].extract_text()
    assert "GameMarketLens" in reader.pages[-1].extract_text()
    assert reader_timestamp(publication.generated_at) in text
    assert reader_timestamp(publication.exported_at) in text
    for asset in assets.images:
        fetched = asset.provenance.fetched_at
        assert f"fetched {reader_timestamp(fetched)}." in body
        assert f"fetched {fetched}" not in body
    assert len(reader.outline) >= 18
    assert any(page.get("/Annots") for page in reader.pages)
    fonts: dict[str, DictionaryObject] = {}
    for page in reader.pages:
        resources = page["/Resources"]
        assert isinstance(resources, DictionaryObject)
        font_map = resources["/Font"]
        assert isinstance(font_map, DictionaryObject)
        for reference in font_map.values():
            font = reference.get_object()
            assert isinstance(font, DictionaryObject)
            fonts[str(font.get("/BaseFont"))] = font
    embedded = [font for name, font in fonts.items() if "GML" in name]
    assert embedded
    for embedded_font in embedded:
        descriptor = embedded_font["/FontDescriptor"]
        assert isinstance(descriptor, DictionaryObject)
        assert "/FontFile2" in descriptor
    assert all("/ToUnicode" in font for font in embedded)
    assert all(len(page.extract_text()) > 40 for page in reader.pages)
    assert all("\ufffd" not in page.extract_text() for page in reader.pages)


def test_canonical_and_limitations_are_never_updated() -> None:
    data = canonical("partial-cover")
    original = JointReportExport.model_validate_json(data)
    digest = hashlib.sha256(data).hexdigest()
    publication = from_joint(data, exported_at=NOW + timedelta(days=1))
    assert publication.coverage == original.coverage == "partial"
    assert [s.limitation for s in publication.sections] == [
        s.limitation for s in original.report.sections
    ]
    assert publication.generated_at == original.report.generated_at.isoformat()
    assert hashlib.sha256(data).hexdigest() == digest
    assert JointReportExport.model_validate_json(data) == original


def test_english_pdf_uses_readable_note_and_links_to_exact_original() -> None:
    saved = JointReportExport.model_validate_json(canonical("partial-cover"))
    note = "Retrieved 2026-10-04T15:42:03.405977+00:00; expiry unknown."
    sections = tuple(
        section.model_copy(update={"limitation": note})
        if section.section_id == "game_profile"
        else section
        for section in saved.report.sections
    )
    report = saved.report.model_copy(update={"sections": sections})
    updated = saved.model_copy(update={"report": report})
    markdown = render_joint_markdown(updated)
    updated = updated.model_copy(
        update={
            "report": report.model_copy(update={"markdown": markdown}),
            "markdown": markdown,
        }
    )
    data = updated.model_dump_json().encode()
    publication, assets = prepared("partial-cover", original=data)
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    readable = "Retrieved 2026-10-04 15:42 UTC; expiry unknown."
    page_text = [" ".join(page.extract_text().split()) for page in reader.pages]
    body_index = next(i for i, text in enumerate(page_text) if readable in text)
    original_index = next(i for i, text in enumerate(page_text) if note in text)
    assert original_index > body_index
    assert note not in " ".join(page_text[:original_index])
    assert sum(text.count(note) for text in page_text) == 1
    for source, target in ((body_index, original_index), (original_index, body_index)):
        destination_page = reader.pages[target].indirect_reference
        assert destination_page is not None
        assert any(
            (destination := reference.get_object().get("/Dest"))
            and destination[0].idnum == destination_page.idnum
            for reference in reader.pages[source].get("/Annots", [])
        )
    assert publication.canonical_sha256 == hashlib.sha256(data).hexdigest()
    profile = next(s for s in publication.sections if s.key == "game_profile")
    assert profile.limitation == note


def test_no_admission_does_not_read_keys_or_build_client() -> None:
    def forbidden() -> tuple[str, str]:
        raise AssertionError("Ambient key access is forbidden.")

    def network(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unadmitted provider probe is forbidden.")

    provider = IgdbPresentationAssets(None, forbidden, httpx.MockTransport(network))
    assert not provider.prepare(14593, "0" * 64, threading.Event()).images


@pytest.mark.parametrize(
    "identifier",
    [
        "../file",
        "file:///x",
        "data:image/png,x",
        "x?token=y",
        "x/y",
        "",
    ],
)
def test_asset_path_cannot_be_a_url_or_traversal(identifier: str) -> None:
    with pytest.raises(AssetUnavailable):
        image_url(identifier, "1080p")


@pytest.mark.parametrize(
    "data",
    [
        b"<html>not an image</html>",
        b'<svg xmlns="http://www.w3.org/2000/svg"/>',
        b"GIF89a" + b"\0" * 100,
        b"\x89PNG\r\n\x1a\n",
    ],
)
def test_bad_images_are_rejected_by_actual_decode(data: bytes) -> None:
    with pytest.raises(AssetUnavailable):
        safe_image(
            data,
            game_id=1,
            kind="artwork",
            asset_id=1,
            image_id="test",
            size="1080p",
            fetched_at=NOW,
            use_basis=BASIS,
        )


@pytest.mark.parametrize(
    "payload",
    [
        [{"id": 2}],
        [{"id": True}],
        [],
        [{"id": 1, "url": "http://127.0.0.1"}],
        [{"id": 1, "artworks": [{"id": 2, "image_id": "../x"}]}],
    ],
)
def test_exact_metadata_boundary(payload: object) -> None:
    with pytest.raises(AssetUnavailable):
        select_candidates(payload, 1)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/a",
        "https://localhost/a",
        "https://example.com/?token=x",
    ],
)
def test_private_links_do_not_enter_publication(url: str) -> None:
    with pytest.raises(ValueError):
        public_link(url)


def test_single_immediate_lease_is_shared_across_runtime_instances() -> None:
    first, second = PdfEngine(), PdfEngine(render_seconds=16)
    assert first.render_seconds == 12 and second.render_seconds == 16
    cancellation = threading.Event()
    with first.lease(cancellation):
        with pytest.raises(PdfBusy):
            with second.lease(threading.Event()):
                raise AssertionError("A second render must not be queued.")
        first.close()
        assert cancellation.is_set()
    with pytest.raises(PdfCancelled):
        with first.lease(threading.Event()):
            raise AssertionError("Closed renderer must reject work.")
    with second.lease(threading.Event()):
        pass


def test_real_worker_finishes_and_timeout_kills_process() -> None:
    publication, assets = prepared("rich-artwork")
    parent = psutil.Process()
    before = {p.pid for p in parent.children(recursive=True)}
    result = isolated_render(publication, assets, threading.Event())
    assert len(PdfReader(io.BytesIO(result)).pages) > 10
    with pytest.raises(PdfUnavailable):
        isolated_render(publication, assets, threading.Event(), timeout=0.001)
    assert {p.pid for p in parent.children(recursive=True)} == before


def test_running_worker_cancelled_without_private_result_or_child() -> None:
    publication, assets = prepared("bilingual-no-image")
    parent = psutil.Process()
    before = {p.pid for p in parent.children(recursive=True)}
    event = threading.Event()
    timer = threading.Timer(0.02, event.set)
    timer.start()
    try:
        with pytest.raises(PdfCancelled):
            isolated_render(publication, assets, event)
    finally:
        timer.cancel()
        timer.join()
    assert {p.pid for p in parent.children(recursive=True)} == before
