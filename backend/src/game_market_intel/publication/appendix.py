"""Concise PDF reading, with immutable evidence left behind normal owner access."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from uuid import UUID

from game_market_intel.public_links import public_link
from game_market_intel.publication.reading_notes import label as words
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def saved_evidence_url(
    origin: str | None,
    report_id: str,
    language: ReportLanguage | None,
    revision: UUID | None = None,
) -> str | None:
    if origin is None:
        return None
    # Only the configured, already-authorized origin is supplied by the BFF.
    # Local/offline exports retain their complete appendix instead of dead links.
    try:
        public_link(origin)
    except ValueError:
        return None
    parts = urlsplit(origin)
    if (
        parts.scheme != "https"
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        return None
    parameters: dict[str, str] = {}
    if language is not None:
        parameters["language"] = language
    if revision is not None:
        parameters["revision"] = str(revision)
    query = "?" + urlencode(parameters) if parameters else ""
    return (
        origin.rstrip("/")
        + "/reports/"
        + quote(report_id, safe="")
        + query
        + "#evidence"
    )


def validate_saved_evidence_url(value: str, report_id: str) -> None:
    public_link(value)
    parts = urlsplit(value)
    parameters = parse_qsl(parts.query, keep_blank_values=True)
    if (
        parts.scheme != "https"
        or parts.path != "/reports/" + quote(report_id, safe="")
        or parts.fragment != "evidence"
        or len(dict(parameters)) != len(parameters)
        or any(key not in {"language", "revision"} for key, _ in parameters)
    ):
        raise ValueError("Saved evidence link does not identify this report.")
    values = dict(parameters)
    if "language" in values and values["language"] not in {"en", "zh-CN", "zh-TW"}:
        raise ValueError("Saved evidence language is invalid.")
    if "revision" in values:
        UUID(values["revision"])


def retained_excerpt(text: str, *, preserve: bool = False) -> str:
    """Keep complete opening sentences; never split a number or sentence."""
    if preserve or len(text) <= 650:
        return text
    # A decimal point is not a sentence boundary. If no safe boundary exists,
    # keep the full original rather than manufacture a misleading fragment.
    boundaries = tuple(re.finditer(r"[。！？]|[.!?](?=\s+[A-Z“\"‘']|\s*$)", text))
    ends = [match.end() for match in boundaries if 160 <= match.end() <= 650]
    return text[: ends[-1]] if ends else text


def evidence_link(layout: _Layout) -> None:
    if layout.p.saved_evidence_url is None:
        return
    layout.paragraph(
        words(
            layout.p.report_language,
            "Open complete saved Evidence (sign-in required)",
            "查看完整的已保存 Evidence（需登录）",
            "查看完整的已儲存 Evidence（需登入）",
        ),
        size=9,
        color=layout.accent,
        url=layout.p.saved_evidence_url,
        after=10,
    )


def excerpt(
    layout: _Layout,
    text: str,
    *,
    preserve: bool = False,
    size: float = 10,
    keep_after: float = 0,
) -> None:
    shown = (
        retained_excerpt(text, preserve=preserve)
        if layout.p.saved_evidence_url
        else text
    )
    if shown != text:
        layout.paragraph(
            words(
                layout.p.report_language,
                "Opening excerpt — not the full source:",
                "开头摘录（非完整原文）：",
                "開頭摘錄（非完整原文）：",
            ),
            size=9,
            color="#536A79",
            after=4,
            keep_after=25,
        )
    layout.paragraph(shown, size=size, after=6, keep_after=keep_after)
    if text != shown:
        evidence_link(layout)
