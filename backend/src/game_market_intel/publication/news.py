"""Read-only C publication, with precise dates and linked retained excerpts."""

from __future__ import annotations

from itertools import batched
from typing import TYPE_CHECKING, Self

from pydantic import model_validator

from game_market_intel.publication.appendix import evidence_link
from game_market_intel.publication.appendix_reuse import return_links
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.news_excerpt import readable_excerpt
from game_market_intel.research_reports.event_presentation import EventPresentation
from game_market_intel.research_reports.news_events import NewsEventTime
from game_market_intel.research_reports.news_presentation import NewsPresentation
from game_market_intel.research_reports.strategy_contract import Hash, Key, Wording
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


class PublicationNews(Closed):
    report_id: Key
    original_sha256: Hash
    presentation: NewsPresentation | EventPresentation

    @model_validator(mode="after")
    def exportable_chain(self) -> Self:
        value = self.presentation
        evidence = {row.evidence.evidence_id: row.evidence for row in value.evidence}
        events = {row.event.event_id: row.event for row in value.events}
        if len(evidence) != len(value.evidence) or len(events) != len(value.events):
            raise ValueError("News publication identities must be unique.")
        if any(not item.pdf_allowed for item in evidence.values()):
            raise ValueError("News evidence is not permitted in PDF.")
        for row in value.events:
            event = row.event
            if not set(row.evidence_ids) <= evidence.keys():
                raise ValueError("News publication evidence is incomplete.")
            retained = tuple(evidence[key] for key in row.evidence_ids)
            if any(item.subject_id != event.subject_id for item in retained):
                raise ValueError("News publication evidence subject differs.")
            if any(
                not any(
                    q.record_sha256 == item.original_sha256 and q.text in item.statement
                    for item in retained
                )
                for q in event.quotes
            ):
                raise ValueError("News publication quote is unavailable.")
            visited = {event.event_id}
            related = event.related_event_id
            while related is not None:
                if related in visited or related not in events:
                    raise ValueError("News publication relation is incomplete.")
                previous = events[related]
                if previous.subject_id != event.subject_id:
                    raise ValueError("News publication relation subject differs.")
                visited.add(related)
                related = previous.related_event_id
        return self


def _text(layout: _Layout, en: str, cn: str, tw: str) -> str:
    language = layout.p.report_language
    return cn if language == "zh-CN" else tw if language == "zh-TW" else en


def _words(layout: _Layout, value: Wording) -> str:
    return value.read(layout.p.report_language or "en")


def _subject(layout: _Layout, subject_id: str) -> str:
    if subject_id == "subject-0":
        return layout.p.title
    if layout.p.strategy:
        for subject in layout.p.strategy.scope.subjects:
            if subject.subject_id == subject_id:
                return subject.title
    assert layout.p.news is not None
    for source in layout.p.news.presentation.collection:
        if source.subject_id == subject_id:
            return f"Steam app {source.steam_app_id}"
    return _text(layout, "Saved subject", "已保存主体", "已儲存主體")


def date_label(value: NewsEventTime) -> str:
    value.require_exact_normalization()
    calendar = value.calendar
    if calendar is None:
        return value.expression
    text = f"{calendar.year:04d}"
    if calendar.month is not None:
        text += f"-{calendar.month:02d}"
    if calendar.day is not None:
        text += f"-{calendar.day:02d}"
    if value.expression.strip() == text:
        return text
    return text + " (" + value.expression + ")"


def section(layout: _Layout, section_id: str) -> None:
    if section_id != "recent_developments":
        return
    if layout.p.news is None:
        if layout.p.event_review_not_run:
            layout.paragraph(
                _text(
                    layout,
                    "The independent event review did not run for this report.",
                    "本次报告的近期动态未进行独立审查。",
                    "本次報告的近期動態未進行獨立審查。",
                )
            )
            return
        layout.paragraph(
            _text(
                layout,
                "This edition contains no saved event review result.",
                "此版报告未收录近期动态的审查结果。",
                "此版報告未收錄近期動態的審查結果。",
            )
        )
        return
    value = layout.p.news.presentation
    layout.paragraph(
        _text(
            layout,
            "Events reported in retained source excerpts",
            "保留来源摘录所述的事件",
            "保留來源摘錄所述的事件",
        ),
        size=12,
        keep_after=45,
    )
    layout.paragraph(
        _text(
            layout,
            "Plans are not completed events. Dates keep source precision; "
            "publication and retrieval times do not establish event dates. "
            "The excerpts do not independently verify events or publisher identity.",
            "计划不等于已经发生。日期保留来源精度；文章发布时间与采集时间不代表事件日期。"
            "摘录不能独立证实事件或发布者身份。",
            "計畫不等於已經發生。日期保留來源精度；文章發布時間與擷取時間不代表事件日期。"
            "摘錄不能獨立證實事件或發布者身分。",
        ),
        size=9,
        color="#536A79",
    )
    if any(row.subject_review is None for row in value.events):
        layout.paragraph(
            _text(
                layout,
                "These earlier summaries did not separately verify game attribution "
                "or links between events. Read them alongside the source excerpts.",
                "这些旧事件摘要未单独核对游戏归属和事件之间的关系，请结合来源摘录阅读。",
                "這些舊事件摘要未單獨核對遊戲歸屬和事件之間的關係，請結合來源摘錄閱讀。",
            ),
            size=9,
            color="#536A79",
        )
    web_gap = isinstance(value, EventPresentation) and any(
        row.failure is not None
        or row.state == "released"
        or any(page.state != "extracted" for page in row.pages)
        for row in value.web_collection
    )
    if (
        web_gap
        or any(row.state != "received" for row in value.collection)
        or value.identity_gaps
    ):
        layout.paragraph(
            _text(
                layout,
                "Coverage is limited: some sources were unavailable or lacked "
                "verified identity. Available evidence is retained.",
                "覆盖有限：部分来源不可用或缺少已确认身份。可用证据仍予以保留。",
                "涵蓋有限：部分來源不可用或缺少已確認身分。可用證據仍予以保留。",
            ),
            size=10,
        )
    if isinstance(value, EventPresentation) and value.events:
        website_ids = {
            row.evidence.evidence_id
            for row in value.evidence
            if row.capture_extent == "provider_extracted_excerpt"
        }
        if all(website_ids.isdisjoint(row.evidence_ids) for row in value.events):
            notice = (
                _text(
                    layout,
                    "The evidence appendix contains official website excerpts. "
                    "None of the events listed here cites them.",
                    "证据附录收录了官网摘录。本节所列动态均未引用这些摘录。",
                    "證據附錄收錄了官網摘錄。本節所列動態均未引用這些摘錄。",
                )
                if website_ids
                else _text(
                    layout,
                    "This timeline includes no excerpts from official game websites.",
                    "本节时间线未收录游戏官网的网页摘录。",
                    "本節時間線未收錄遊戲官網的網頁摘錄。",
                )
            )
            layout.paragraph(notice, size=10, color="#536A79")
    if not value.events:
        if value.withheld_events:
            empty = _text(
                layout,
                "The saved events are unavailable under this export permission.",
                "当前导出权限下无法展示已保存的动态。",
                "目前匯出權限下無法顯示已儲存的動態。",
            )
        elif value.state == "reviewed":
            empty = _text(
                layout,
                "The saved review identified no events eligible for inclusion "
                "from the material it examined.",
                "在本次审查所核对的资料中，没有符合收录条件的动态。",
                "在本次審查所核對的資料中，沒有符合收錄條件的動態。",
            )
        else:
            empty = _text(
                layout,
                "No publishable event is available in this saved material. "
                "This does not establish that no event occurred.",
                "这批已保存资料中没有可展示的事件，不代表没有事件发生。",
                "這批已儲存資料中沒有可展示的事件，不代表沒有事件發生。",
            )
        layout.paragraph(empty)
    numbers = {row.evidence.evidence_id: i for i, row in enumerate(value.evidence, 1)}
    events = {row.event.event_id: row.event for row in value.events}
    for row in value.events:
        event = row.event
        layout.ensure(120)
        status = {
            "reported_plan": _text(
                layout, "Reported plan", "来源所述计划", "來源所述計畫"
            ),
            "reported_occurrence": _text(
                layout, "Reported occurrence", "来源称已发生", "來源稱已發生"
            ),
            "undetermined": _text(
                layout, "Status undetermined", "状态未确定", "狀態未確定"
            ),
        }[event.state]
        layout.paragraph(
            (
                _subject(layout, event.subject_id)
                if row.subject_review is not None
                else _text(layout, "Earlier event summary", "旧事件摘要", "舊事件摘要")
            )
            + " / "
            + status,
            size=9,
            color=layout.accent,
            keep_after=40,
            destinations=("news-event-" + event.event_id,),
        )
        title = _words(layout, event.title)
        layout.paragraph(title, size=12, display=True, keep_after=32)
        title_page = layout.page
        layout.paragraph(_words(layout, event.summary))
        for when, label in (
            (event.occurred, _text(layout, "Occurrence", "发生日期", "發生日期")),
            (event.planned, _text(layout, "Planned", "计划日期", "計畫日期")),
            (event.updated, _text(layout, "Updated", "更新日期", "更新日期")),
        ):
            if when is not None:
                suffix = (
                    ""
                    if when.calendar
                    else _text(
                        layout,
                        " (exact date not established)",
                        "（未确定准确日期）",
                        "（未確定準確日期）",
                    )
                )
                layout.paragraph(label + ": " + date_label(when) + suffix, size=10)
        if not any((event.occurred, event.planned, event.updated)):
            layout.paragraph(
                _text(
                    layout,
                    "The source does not establish an event date.",
                    "来源未确定事件日期。",
                    "來源未確定事件日期。",
                ),
                size=9,
                color="#536A79",
            )
        if event.related_event_id:
            related = events[event.related_event_id]
            label = (
                _text(
                    layout,
                    "Earlier suggested link (unverified): ",
                    "此前建议的关联（未核实）：",
                    "先前建議的關聯（未核實）：",
                )
                if row.subject_review is None
                else _text(
                    layout,
                    "Another report of: ",
                    "同一事件的另一报道：",
                    "同一事件的另一報導：",
                )
                if event.relation == "duplicate_report"
                else _text(layout, "Revision of: ", "修订此前事件：", "修訂先前事件：")
            )
            layout.paragraph(
                label
                + _words(layout, related.title)
                + _text(
                    layout,
                    " (not independent corroboration)",
                    "（不算独立佐证）",
                    "（不算獨立佐證）",
                ),
                size=10,
                destination="news-event-" + related.event_id,
            )
        if row.relation_omitted:
            layout.paragraph(
                _text(
                    layout,
                    "The saved evidence supports this entry. "
                    "Its link to another entry is unconfirmed.",
                    "现有证据支持这条动态。它与另一条动态的关系尚未证实。",
                    "現有證據支持這條動態。它與另一條動態的關係尚未證實。",
                ),
                size=9,
                color="#536A79",
            )
        if row.review_status == "limited":
            layout.paragraph(
                _text(layout, "Evidence limitations: ", "证据限制：", "證據限制：")
                + _words(layout, row.review_reason),
                size=10,
                color="#536A79",
            )
        from game_market_intel.publication.renderer import WIDTH, M, _lines

        review_label = _text(
            layout,
            "AI review and quoted wording (appendix)",
            "AI 审查与引用原文（附录）",
            "AI 審查與引用原文（附錄）",
        )
        citation_rows = tuple(batched(row.evidence_ids, int(WIDTH // 34)))
        review_height = len(_lines(review_label, WIDTH, 9)) * 9 * 1.46 + 9
        block_height = len(citation_rows) * 20 + 4 + review_height
        layout.ensure(block_height)
        if layout.page != title_page:
            layout.paragraph(
                _text(layout, "Sources for: ", "对应动态：", "對應動態：") + title,
                size=10,
                keep_after=block_height,
                destination="news-event-" + event.event_id,
            )
        for keys in citation_rows:
            for column, key in enumerate(keys):
                layout.line(
                    f"[N{numbers[key]}]",
                    M + column * 34,
                    layout.y - 9,
                    9,
                    layout.accent,
                    destination="news-evidence-" + key,
                )
            layout.y -= 20
        layout.y -= 4
        layout.paragraph(
            review_label,
            size=9,
            color=layout.accent,
            destination="news-review-" + event.event_id,
        )
    layout.paragraph(
        _text(
            layout,
            "Source coverage and reading limits (appendix)",
            "来源覆盖与阅读限制（附录）",
            "來源涵蓋與閱讀限制（附錄）",
        ),
        size=10,
        color=layout.accent,
        destination="news-coverage",
        after=18,
    )
    layout.paragraph(
        _text(
            layout,
            "Earlier base-report observations and limitations (appendix)",
            "原报告的观察与限制（附录）",
            "原報告的觀察與限制（附錄）",
        ),
        size=9,
        color=layout.accent,
        destination="news-original",
    )


def evidence(layout: _Layout) -> None:
    if layout.p.news is None:
        return
    value = layout.p.news.presentation
    layout.heading(
        _text(
            layout,
            "Recent-event sources and reading limits",
            "近期事件来源与阅读限制",
            "近期事件來源與閱讀限制",
        ),
        key="news-coverage",
    )
    layout.paragraph(
        _text(layout, "Saved: ", "保存时间：", "儲存時間：")
        + reader_timestamp(value.completed_at),
        size=9,
    )
    for row in value.collection:
        state = (
            _text(layout, "Retained", "已保留", "已保留")
            if row.state == "received"
            else _text(layout, "Unavailable", "不可用", "不可用")
            if row.state == "failed"
            else _text(layout, "Not started", "未开始", "未開始")
        )
        layout.paragraph(
            _subject(layout, row.subject_id) + " / " + state, size=11, keep_after=30
        )
        layout.paragraph(
            _text(layout, "Publication window: ", "文章发布窗口：", "文章發布期間：")
            + reader_timestamp(row.publication_window_start)
            + " - "
            + reader_timestamp(row.publication_window_end),
            size=9,
        )
        layout.paragraph(
            _text(
                layout,
                "Excerpt request limit / visible excerpts: ",
                "摘录请求上限／本导出可见摘录：",
                "摘錄請求上限／本匯出可見摘錄：",
            )
            + f"{row.requested_items} / {row.visible_excerpt_count}",
            size=9,
        )
        if row.reason:
            explanation = (
                _text(
                    layout,
                    "Source waiting time expired.",
                    "来源等待超时。",
                    "來源等待逾時。",
                )
                if row.reason in ("news_timeout", "source_wait_expired")
                else _text(
                    layout,
                    "Source collection did not start.",
                    "该来源采集未开始。",
                    "該來源採集未開始。",
                )
                if row.state == "not_started"
                else _text(
                    layout,
                    "Source collection was unavailable.",
                    "该来源未能完成采集。",
                    "該來源未能完成採集。",
                )
            )
            layout.paragraph(
                explanation + " (" + row.reason + ")",
                size=9,
                color="#536A79",
            )
    if isinstance(value, EventPresentation):
        for source in value.web_collection:
            layout.paragraph(
                _text(layout, "Web discovery", "网页发现", "網頁發現")
                if source.kind == "search"
                else _text(layout, "Web extraction", "网页提取", "網頁擷取"),
                size=11,
                keep_after=30,
            )
            if source.state == "released":
                message = _text(
                    layout,
                    "This request was not dispatched.",
                    "该请求未派发。",
                    "該請求未派發。",
                )
            elif source.failure is not None:
                message = _text(
                    layout,
                    "Collection did not finish; other usable sources remain.",
                    "采集未完成，其他可用来源仍予以保留。",
                    "採集未完成，其他可用來源仍予以保留。",
                )
            elif source.kind == "search":
                message = _text(
                    layout,
                    "Discovery candidates (not evidence): ",
                    "发现的候选页面（不算证据）：",
                    "發現的候選頁面（不算證據）：",
                ) + str(source.candidate_count)
            else:
                visible = sum(page.evidence_id is not None for page in source.pages)
                message = (
                    _text(
                        layout,
                        "Readable excerpts / requested pages: ",
                        "可阅读摘录／请求页面：",
                        "可閱讀摘錄／請求頁面：",
                    )
                    + f"{visible} / {len(source.pages)}"
                )
            layout.paragraph(message, size=9)
            missing = sum(page.state != "extracted" for page in source.pages)
            if missing:
                layout.paragraph(
                    _text(
                        layout,
                        "Pages without usable text: ",
                        "没有可用正文的页面：",
                        "沒有可用正文的頁面：",
                    )
                    + str(missing),
                    size=9,
                    color="#536A79",
                )
    if value.identity_gaps:
        layout.paragraph(
            _text(
                layout,
                "Subjects without verified news identity: ",
                "缺少已确认新闻身份的主体：",
                "缺少已確認新聞身分的主體：",
            )
            + str(len(value.identity_gaps)),
            size=10,
        )
    layout.paragraph(
        _text(
            layout,
            "Excluded events / events withheld from this export: ",
            "未收录事件／本导出不可展示的事件：",
            "未收錄事件／本匯出不可展示的事件：",
        )
        + f"{value.excluded_events} / {value.withheld_events}",
        size=9,
    )
    if value.review_coverage == "incomplete":
        layout.paragraph(
            _text(
                layout,
                "AI review did not cover all retained input.",
                "AI 审查未覆盖全部保留输入。",
                "AI 審查未涵蓋全部保留輸入。",
            ),
            size=10,
        )
    from game_market_intel.publication.renderer import WIDTH, _lines

    first_web_excerpt: dict[tuple[str, str, str], tuple[int, str]] = {}
    for index, entry in enumerate(value.evidence, 1):
        item = entry.evidence
        repeated = None
        if (
            layout.p.saved_evidence_url
            and entry.capture_extent == "provider_extracted_excerpt"
            and not entry.locally_truncated
        ):
            key = (item.subject_id, item.source_id, item.statement)
            repeated = first_web_excerpt.get(key)
            if repeated is None:
                first_web_excerpt[key] = (index, "news-evidence-" + item.evidence_id)
        heading = [
            (f"[N{index}] " + entry.source_title, 12, "#172D3D"),
            (
                item.attribution
                + " / "
                + (
                    entry.feed_name
                    or _text(layout, "Web excerpt", "网页摘录", "網頁摘錄")
                )
                + (" / " + entry.source_author if entry.source_author else ""),
                9,
                "#172D3D",
            ),
            (
                _text(
                    layout,
                    "Published / retrieved: ",
                    "发布／采集时间：",
                    "發布／擷取時間：",
                )
                + (
                    reader_timestamp(entry.published_at)
                    if entry.published_at is not None
                    else _text(layout, "Unknown", "未知", "未知")
                )
                + " / "
                + reader_timestamp(item.retrieved_at),
                9,
                "#172D3D",
            ),
        ]
        if entry.capture_extent == "provider_extracted_excerpt":
            heading.append(
                (
                    _text(
                        layout,
                        "The heading comes from search discovery; authorship and "
                        "publication time have not been verified.",
                        "标题来自搜索发现资料；作者与发布时间未经核实。",
                        "標題來自搜尋發現資料；作者與發布時間未經核實。",
                    ),
                    9,
                    "#536A79",
                )
            )
        note = _text(
            layout,
            "Retained excerpt only; not a full-page capture.",
            "仅保留摘录，并非完整页面存档。",
            "僅保留摘錄，並非完整頁面存檔。",
        ) + (
            _text(layout, " Locally shortened.", " 已在本地截短。", " 已在本機截短。")
            if entry.locally_truncated
            else ""
        )
        statement = (
            readable_excerpt(item.statement)
            if layout.p.saved_evidence_url
            else item.statement
        )
        reformatted = repeated is None and statement != item.statement
        if repeated is not None:
            statement = (
                _text(layout, "Read the same excerpt at", "相同摘录见", "相同摘錄見")
                + f" [N{repeated[0]}]"
            )
        if reformatted:
            note += _text(
                layout,
                " Link formatting simplified; "
                "the complete saved record is linked below.",
                " 链接格式已简化；下方可查看完整保存记录。",
                " 連結格式已簡化；下方可查看完整儲存紀錄。",
            )
        back = _text(layout, "Return to recent events", "返回近期事件", "返回近期事件")
        shared_returns = return_links(layout, "news-evidence-" + item.evidence_id)
        # Reserve all return links with the last excerpt lines as well.
        tail = (
            sum(
                len(_lines(text, WIDTH, 9)) * 9 * 1.46 + 9
                for text in (
                    note,
                    item.source_url,
                    back,
                    *(s for s, _ in shared_returns),
                )
            )
            + 9
            + (24 if reformatted else 0)
        )
        rows = len(_lines(statement, WIDTH, 11))
        opening = min(rows, 2) * 11 * 1.46 + 9 + (tail if rows <= 2 else 0)
        # Short entries move as a unit. Long excerpts retain all text and can
        # split, keeping their final lines, source and return link together.
        layout.ensure(
            sum(
                len(_lines(text, WIDTH, size)) * size * 1.46 + 9
                for text, size, _ in heading
            )
            + opening
        )
        for position, (text, size, color) in enumerate(heading):
            layout.paragraph(
                text,
                size=size,
                color=color,
                destinations=("news-evidence-" + item.evidence_id,)
                if position == 0
                else (),
            )
        if repeated is None:
            layout.paragraph(statement, keep_after=tail)
        else:
            layout.paragraph(
                statement, keep_after=tail, destination=repeated[1], color=layout.accent
            )
        layout.paragraph(note, size=9, color="#536A79")
        if reformatted:
            evidence_link(layout)
        layout.paragraph(
            item.source_url, size=9, color=layout.accent, url=item.source_url
        )
        for label, destination in shared_returns:
            layout.paragraph(
                label, size=9, destination=destination, color=layout.accent
            )
        layout.paragraph(
            back,
            size=9,
            color=layout.accent,
            destination="recent_developments",
            after=18,
        )
    for review in value.events:
        layout.ensure(100)
        layout.paragraph(
            _text(layout, "AI review: ", "AI 审查：", "AI 審查：")
            + _words(layout, review.event.title),
            size=11,
            keep_after=32,
            destinations=("news-review-" + review.event.event_id,),
        )
        layout.paragraph(_words(layout, review.review_reason), size=10, color="#536A79")
        for quote in review.event.quotes:
            layout.paragraph(quote.text, size=10)
        layout.paragraph(
            _text(layout, "Return to event", "返回事件", "返回事件"),
            size=9,
            color=layout.accent,
            destination="news-event-" + review.event.event_id,
        )
    original = next(s for s in layout.p.sections if s.key == "recent_developments")
    layout.ensure(100)
    layout.heading(
        _text(
            layout, "Earlier base-report observations", "原报告的观察", "原報告的觀察"
        ),
        key="news-original",
    )
    layout.paragraph(
        _text(
            layout,
            "These notes describe the base report before the saved event review; "
            "they do not replace the event evidence above.",
            "以下说明属于事件审查之前的原报告，不代替上方已保存的事件证据。",
            "以下說明屬於事件審查之前的原報告，不代替上方已儲存的事件證據。",
        ),
        size=10,
        color="#536A79",
    )
    for block in original.blocks:
        layout.block(block, section=original.key)
    if original.reader_notes:
        layout.anchor("note-reading-" + original.key)
        for note in original.reader_notes:
            layout.paragraph(note, size=10, color="#536A79")
        if original.limitation:
            layout.paragraph(
                layout.copy("Original saved note: see Sources & evidence."),
                size=9,
                color=layout.accent,
                destination="note-original-" + original.key,
            )
    elif original.limitation:
        layout.paragraph(original.limitation, size=10, color="#536A79")
    layout.paragraph(
        _text(layout, "Return to recent events", "返回近期事件", "返回近期事件"),
        size=9,
        color=layout.accent,
        destination="recent_developments",
        after=18,
    )
