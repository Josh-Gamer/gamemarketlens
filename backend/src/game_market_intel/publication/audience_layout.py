"""Paired geographic estimates and retained language evidence for PDF reading."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.appendix import language_summary
from game_market_intel.publication.audience_language_layout import (
    language_gap,
    language_table,
)
from game_market_intel.publication.commercial import AUDIENCE_CHAPTER
from game_market_intel.publication.commercial_country_layout import country_table
from game_market_intel.publication.commercial_layout import (
    evidence_rows,
    field_label,
    words,
)
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.play_layout import evidence as play_evidence
from game_market_intel.research_reports.audience_presentation import (
    SubjectLanguageReading,
    SubjectPlayReading,
)
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def title(language: ReportLanguage | None) -> str:
    return words(
        language,
        "Audience geography and language support",
        "受众地域与语言支持",
        "受眾地域與語言支援",
    )


def language_sources(layout: _Layout) -> tuple[SubjectLanguageReading, ...]:
    value = layout.p.commercial
    if value is None or value.presentation.audience is None:
        return ()
    material = value.presentation.audience.material
    return tuple(row for row in material.subjects if row.source) if material else ()


def _name(layout: _Layout, subject_id: str, fallback: str) -> str:
    if layout.p.strategy:
        for row in layout.p.strategy.scope.subjects:
            if row.subject_id == subject_id:
                return row.title
    return fallback


def section(layout: _Layout, section_id: str) -> None:
    from game_market_intel.publication.renderer import WIDTH, _lines

    value = layout.p.commercial
    if value is None or section_id != AUDIENCE_CHAPTER:
        return
    audience = value.presentation.audience
    if audience is None:
        return
    language = layout.p.report_language
    layout.paragraph(
        words(
            language,
            "Compare the saved geographic estimates and language listings for each "
            "game. These separate sources do not measure language demand or "
            "localization return.",
            "按游戏查看已保存的地域估计与语言列表。两类来源相互独立，"
            "不能据此判断语言需求或本地化回报。",
            "按遊戲查看已儲存的地域估計與語言清單。兩類來源相互獨立，"
            "不能據此判斷語言需求或在地化回報。",
        )
    )
    languages = {
        row.subject_id: row
        for row in (audience.material.subjects if audience.material else ())
    }
    countries = {
        row.subject_id: row
        for slot in value.presentation.phases
        for row in (slot.material.subjects if slot.material else ())
    }
    identities = tuple(dict.fromkeys((*languages, *countries)))
    numbers = {row.key: index for index, row in enumerate(evidence_rows(layout), 1)}
    language_numbers = {
        row.subject_id: index for index, row in enumerate(language_sources(layout), 1)
    }
    if not identities:
        layout.paragraph(
            words(
                language,
                "No audience or language material has been saved for this report.",
                "该报告尚未保存受众或语言资料。",
                "該報告尚未儲存受眾或語言資料。",
            )
        )
    for index, subject_id in enumerate(identities, 1):
        source = languages.get(subject_id)
        commercial = countries.get(subject_id)
        fallback = (
            source.source.title
            if source and source.source
            else commercial.source.name
            if commercial and commercial.source and commercial.source.name
            else words(language, "Saved game", "已保存游戏", "已儲存遊戲") + f" {index}"
        )
        game_title = _name(layout, subject_id, fallback)
        country = commercial.countries if commercial else None
        caption = field_label("countryData", language)
        if country:
            caption += f" [G{numbers[country.evidence_id]}]"
        country_keep = 160 + 25 * len(country.outcome.rows) if country else 28
        caption_height = len(_lines(caption, WIDTH, 11)) * 11 * 1.46 + 9
        layout.paragraph(game_title, size=13, keep_after=caption_height + country_keep)
        layout.paragraph(
            caption,
            size=11,
            keep_after=country_keep,
            destination="commercial-evidence-" + country.evidence_id
            if country
            else None,
        )
        if country:
            country_table(layout, country)
        else:
            layout.paragraph(
                words(
                    language,
                    "No usable saved distribution.",
                    "没有可用的已保存分布。",
                    "沒有可用的已儲存分布。",
                ),
                size=10,
            )
        layout.paragraph(
            game_title
            + " · "
            + words(
                language,
                "Listed language support",
                "已列出的语言支持",
                "已列出的語言支援",
            ),
            size=11,
            keep_after=100,
        )
        if source and source.coverage:
            language_table(
                layout,
                source.coverage,
                game_title=game_title,
                evidence_destination="audience-evidence-" + subject_id,
            )
        else:
            layout.paragraph(
                words(
                    language,
                    "Language material is not available for this reading use "
                    "or retention period.",
                    "语言资料不适用于当前阅读用途或保管期限。",
                    "語言資料不適用於目前閱讀用途或保管期限。",
                )
                if source and source.state == "withheld"
                else language_gap(layout, None),
                size=10,
            )
        if source and source.source:
            layout.paragraph(
                f"[L{language_numbers[subject_id]}] IGDB · "
                + words(language, "Retrieved: ", "采集时间：", "擷取時間：")
                + reader_timestamp(source.source.retrieved_at),
                size=9,
                color=layout.accent,
                destination="audience-evidence-" + subject_id,
                after=18,
            )


def evidence(layout: _Layout) -> None:
    from game_market_intel.publication.renderer import WIDTH, _lines

    sources = language_sources(layout)
    if not sources:
        return
    language = layout.p.report_language
    has_play = any(isinstance(subject, SubjectPlayReading) for subject in sources)
    layout.heading(
        words(
            language,
            "Language and play source evidence",
            "语言与玩法来源证据",
            "語言與玩法來源證據",
        )
        if has_play
        else words(
            language, "Language source evidence", "语言来源证据", "語言來源證據"
        ),
        key="audience-coverage",
        keep_after=240 if layout.p.saved_evidence_url else 100,
    )
    layout.paragraph(
        words(
            language,
            "Use the source references below to verify language coverage. "
            "Names and support types preserve source wording; "
            "missing categories remain unknown.",
            "通过下列来源核对语言覆盖。名称和支持类型沿用来源用语；缺失类别仍属未知。",
            "透過下列來源核對語言涵蓋。名稱和支援類型沿用來源用語；缺失類別仍屬未知。",
        )
        if not has_play
        else words(
            language,
            "Verify language and play listings against the saved source references. "
            "Names preserve source wording; missing fields remain unknown.",
            "通过已保存的来源核对语言与玩法资料。名称保留来源用语；缺失字段仍属未知。",
            "透過已儲存的來源核對語言與玩法資料。名稱保留來源用語；缺失欄位仍屬未知。",
        ),
        size=10,
    )
    for index, subject in enumerate(sources, 1):
        source, coverage = subject.source, subject.coverage
        assert source is not None and coverage is not None
        layout.paragraph(
            f"[L{index}] " + _name(layout, subject.subject_id, source.title),
            size=12,
            keep_after=200 if layout.p.saved_evidence_url else 90,
            destinations=("audience-evidence-" + subject.subject_id,),
        )
        layout.paragraph(
            f"IGDB · {source.title} · ID {source.igdb_id}",
            size=10,
            url=source.url,
        )
        layout.paragraph(
            words(language, "Retrieved: ", "采集时间：", "擷取時間：")
            + reader_timestamp(source.retrieved_at),
            size=9,
            color="#536A79",
        )
        if isinstance(subject, SubjectPlayReading):
            play_evidence(layout, subject)
        if layout.p.saved_evidence_url:
            if not coverage.rows:
                layout.paragraph(language_gap(layout, coverage), size=10)
            language_summary(layout, coverage)
            continue
        layout.paragraph(source.content_sha256, size=8, color="#536A79", after=9)
        if not coverage.rows:
            layout.paragraph(language_gap(layout, coverage), size=10)
        for row in coverage.rows:
            identity = row.language
            names = (
                words(
                    language,
                    "Name / native name: ",
                    "名称／本地名称：",
                    "名稱／本地名稱：",
                )
                + identity.name
                if identity.name and identity.name == identity.native_name
                else words(language, "Name: ", "名称：", "名稱：")
                + (identity.name or "—")
                + words(language, " · Native name: ", " · 本地名称：", " · 本地名稱：")
                + (identity.native_name or "—")
            )
            fields = (
                (
                    row.locator
                    + f" · ID {row.id} · "
                    + words(
                        language,
                        "Source entry updated: ",
                        "来源记录更新时间：",
                        "來源紀錄更新時間：",
                    )
                    + (
                        reader_timestamp(row.updated_at)
                        if row.updated_at
                        else words(language, "Not supplied", "未提供", "未提供")
                    ),
                    8.5,
                    layout.accent,
                    2,
                ),
                (
                    names + f" · {identity.locale or '—'} · ID {identity.id}",
                    9,
                    "#172D3D",
                    2,
                ),
                (
                    words(
                        language,
                        "Source support type: ",
                        "来源支持类型：",
                        "來源支援類型：",
                    )
                    + row.language_support_type.name
                    + f" · ID {row.language_support_type.id}",
                    9,
                    "#172D3D",
                    8,
                ),
            )
            # Bounded source fields fit one page. Keep each measured record
            # together instead of stranding its type or date on the next page.
            layout.ensure(
                sum(
                    len(_lines(text, WIDTH, size)) * size * 1.46 + after
                    for text, size, _, after in fields
                )
            )
            for text, size, color, after in fields:
                layout.paragraph(text, size=size, color=color, after=after)
        reasons = {
            "invalid_row": ("Invalid entry", "记录无效", "紀錄無效"),
            "foreign_game": ("Different game", "属于其他游戏", "屬於其他遊戲"),
            "duplicate_id": ("Duplicate relation", "关系记录重复", "關係紀錄重複"),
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
        for omission in coverage.omissions:
            layout.paragraph(
                f"/language_supports/{omission.source_index}: "
                + words(language, *reasons[omission.reason]),
                size=9,
            )
        layout.paragraph(
            words(
                language,
                "Return to audience and languages",
                "返回受众与语言",
                "返回受眾與語言",
            ),
            size=9,
            color=layout.accent,
            destination=AUDIENCE_CHAPTER,
            after=18,
        )
