"""Concise PDF reading, with immutable evidence left behind normal owner access."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from uuid import UUID

from game_market_intel.public_links import public_link
from game_market_intel.publication.commercial_layout import words
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout
    from game_market_intel.sources.igdb_language_support import IgdbLanguageSupports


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


def language_summary(layout: _Layout, coverage: IgdbLanguageSupports) -> None:
    from collections import Counter

    language = layout.p.report_language
    count = len(coverage.rows)
    identities = len({row.language.id for row in coverage.rows})
    layout.paragraph(
        words(
            language,
            f"Saved list: {identities} languages in {count} source relations. "
            "The chapter shows a source-order overview; "
            "this appendix does not repeat the list.",
            f"已保存列表包含 {identities} 种语言、{count} 条来源关系。"
            "正文按来源顺序展示概览，附录不再重复列表。",
            f"已儲存清單包含 {identities} 種語言、{count} 條來源關係。"
            "正文依來源順序展示概覽，附錄不再重複清單。",
        ),
        size=10,
    )
    layout.paragraph(
        words(
            language,
            "Listings do not establish platform/edition coverage or "
            "localization demand. Missing categories remain unknown; "
            "unfamiliar support types are not inferred.",
            "列表不能证明各平台／版本均适用，也不能证明本地化需求。"
            "未列出的类别仍属未知，不推断陌生支持类型的含义。",
            "清單不能證明各平台／版本均適用，也不能證明在地化需求。"
            "未列出的類別仍屬未知，不推斷陌生支援類型的含義。",
        ),
        size=9,
        color="#536A79",
    )
    reasons = {
        "invalid_row": ("Invalid entries", "无效记录", "無效紀錄"),
        "foreign_game": ("Different game", "属于其他游戏", "屬於其他遊戲"),
        "duplicate_id": ("Duplicate relations", "重复关系", "重複關係"),
        "conflicting_language": (
            "Conflicting language identity",
            "语言身份冲突",
            "語言身分衝突",
        ),
        "conflicting_support_type": (
            "Conflicting support type",
            "支持类型冲突",
            "支援類型衝突",
        ),
    }
    for reason, total in Counter(row.reason for row in coverage.omissions).items():
        layout.paragraph(
            words(language, "Excluded: ", "未收录：", "未收錄：")
            + words(language, *reasons[reason])
            + f" · {total}",
            size=9,
        )
    evidence_link(layout)
    layout.paragraph(
        words(
            language,
            "Return to audience and languages",
            "返回受众与语言",
            "返回受眾與語言",
        ),
        size=9,
        color=layout.accent,
        destination="audience_context",
        after=18,
    )
