"""Saved C PDF retains independent evidence and never fabricates source coverage."""

from __future__ import annotations

import hashlib
import io
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.news import PublicationNews, date_label
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.news_events import (
    NewsEventQuote,
    NewsEventTime,
    explicit_calendar,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_news_presentation import read
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_news_presentation import read
    from tests.unit.test_saved_news import Fixture, fixture


def publication(case: Fixture, language: ReportLanguage = "en") -> Publication:
    reader = read(case, "pdf")
    return from_joint(
        case.canonical,
        exported_at=case.value.completed_at + timedelta(days=1),
        presentation=presentation(case.canonical, language),
        news=PublicationNews(
            report_id=case.value.original.report_id,
            original_sha256=hashlib.sha256(case.canonical).hexdigest(),
            presentation=reader,
        ),
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_source_failure_keeps_independent_events_in_pdf(
    language: ReportLanguage, tmp_path: Path
) -> None:
    case = fixture(source_failure=True)
    value = publication(case, language)
    assert value.news is not None and value.strategy is None
    assert len(value.news.presentation.events) == 1
    before = case.canonical, case.value.to_bytes()
    data = render_pdf(value, AssetBundle())
    (tmp_path / (language + ".pdf")).write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    text = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    event = value.news.presentation.events[0]
    excerpt = value.news.presentation.evidence[0]
    assert "".join(event.event.title.read(language).split()) in text
    assert "".join(excerpt.evidence.statement.split()) in text
    assert "news_upstream" in text and "[N1]" in text
    assert len(value.sections) == 14
    for section in value.sections:
        assert "".join(section.title.split()) in text
    targets = []
    for page in pdf.pages:
        for annotation in page.get("/Annots", []):
            link = annotation.get_object()
            if "/Dest" not in link:
                continue
            destination = link["/Dest"][0]
            target = next(p for p in pdf.pages if p.indirect_reference == destination)
            targets.append("".join(target.extract_text().split()))
    assert any("[N1]" in target and "news_upstream" in target for target in targets)
    earlier = {
        "en": "These notes describe the base report before the saved event review",
        "zh-CN": "以下说明属于事件审查之前的原报告",
        "zh-TW": "以下說明屬於事件審查之前的原報告",
    }[language]
    assert any("".join(earlier.split()) in target for target in targets)
    assert before == (case.canonical, case.value.to_bytes())


@pytest.mark.parametrize(
    ("language", "unpublished", "reviewed"),
    [
        (
            "en",
            "This edition contains no saved event review result.",
            "no events eligible for inclusion",
        ),
        ("zh-CN", "此版报告未收录近期动态的审查结果。", "没有符合收录条件的动态"),
        ("zh-TW", "此版報告未收錄近期動態的審查結果。", "沒有符合收錄條件的動態"),
    ],
)
def test_event_chapter_distinguishes_missing_result_from_reviewed_empty(
    language: ReportLanguage, unpublished: str, reviewed: str
) -> None:
    value = publication(fixture(source_failure=True), language)
    assert value.news is not None
    review = value.news.presentation
    empty = review.model_copy(
        update={
            "events": (),
            "excluded_events": review.excluded_events + len(review.events),
        }
    )
    for news, expected, absent in (
        (None, unpublished, reviewed),
        (value.news.model_copy(update={"presentation": empty}), reviewed, unpublished),
    ):
        pdf = render_pdf(value.model_copy(update={"news": news}), AssetBundle())
        pages = PdfReader(io.BytesIO(pdf)).pages
        text = "".join("".join(page.extract_text().split()) for page in pages)
        assert "".join(expected.split()) in text
        assert "".join(absent.split()) not in text


@pytest.mark.parametrize(
    ("language", "message"),
    [
        ("en", "The independent event review did not run for this report."),
        ("zh-CN", "本次报告的近期动态未进行独立审查。"),
        ("zh-TW", "本次報告的近期動態未進行獨立審查。"),
    ],
)
def test_closed_report_with_never_dispatched_event_roles(
    language: ReportLanguage, message: str
) -> None:
    case = fixture(source_failure=True)
    value = from_joint(
        case.canonical,
        exported_at=case.value.completed_at,
        presentation=presentation(case.canonical, language),
        event_review_not_run=True,
    )
    pdf = PdfReader(io.BytesIO(render_pdf(value, AssetBundle())))
    compact = "".join("".join(page.extract_text().split()) for page in pdf.pages)
    assert "".join(message.split()) in compact


@pytest.mark.parametrize("kind", ["empty", "identity"])
def test_no_saved_events_keeps_root_with_explicit_limited_scope(
    kind: Literal["empty", "identity"],
) -> None:
    value = publication(fixture(kind, source_failure=kind == "empty"))
    pdf = PdfReader(io.BytesIO(render_pdf(value, AssetBundle())))
    text = " ".join(" ".join(page.extract_text() for page in pdf.pages).split())
    assert "No publishable event" in text
    assert "does not establish that no event occurred" in text
    assert value.news is not None and value.news.presentation.events == ()
    assert all(section.title in text for section in value.sections)


@pytest.mark.parametrize("change", ["original", "owner_report", "permission", "quote"])
def test_news_export_rejects_wrong_binding_or_disallowed_chain(change: str) -> None:
    value = publication(fixture())
    data = value.model_dump(mode="json")
    assert value.news is not None
    if change == "original":
        data["news"]["original_sha256"] = "0" * 64
    elif change == "owner_report":
        data["news"]["report_id"] = "report-another"
    elif change == "permission":
        data["news"]["presentation"]["evidence"][0]["evidence"]["pdf_allowed"] = False
    else:
        data["news"]["presentation"]["events"][0]["event"]["quotes"][0]["text"] = (
            "Unsupported claim."
        )
    with pytest.raises(ValueError):
        Publication.model_validate(data)


@pytest.mark.parametrize("expression", ["2030", "2030-02", "2030-02-06", "next month"])
def test_pdf_date_precision_does_not_invent_day_or_utc(expression: str) -> None:
    date = NewsEventTime(
        quote=NewsEventQuote(record_sha256="1" * 64, text="Planned " + expression),
        expression=expression,
        calendar=explicit_calendar(expression),
    )
    assert date_label(date) == expression
    assert "UTC" not in date_label(date)
