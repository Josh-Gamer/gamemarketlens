"""Reader-facing commercial chapter and short linked evidence citations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from game_market_intel.publication.commercial import (
    AUDIENCE_CHAPTER,
    COMMERCIAL_CHAPTER,
)
from game_market_intel.publication.commercial_country_layout import country_table
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.reader import rounded
from game_market_intel.research_reports.gamalytic_presentation import (
    GamalyticSubjectPresentation,
)
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def words(language: ReportLanguage | None, en: str, cn: str, tw: str) -> str:
    return cn if language == "zh-CN" else tw if language == "zh-TW" else en


def title(language: ReportLanguage | None) -> str:
    return words(
        language, "Scale and play investment", "规模与游玩投入", "規模與遊玩投入"
    )


def field_label(field: str, language: ReportLanguage | None) -> str:
    return words(
        language,
        *{
            "copiesSold": ("Estimated copies sold", "估计销量", "估計銷量"),
            "players": ("Estimated players", "估计玩家数", "估計玩家數"),
            "owners": ("Estimated owners", "估计拥有者数", "估計擁有者數"),
            "avgPlaytime": ("Average played time", "平均游玩时长", "平均遊玩時長"),
            "countryData": (
                "Estimated players by country",
                "估计玩家国家分布",
                "估計玩家國家分布",
            ),
            "description": (
                "Supplier short description",
                "供应商短描述",
                "供應商短描述",
            ),
        }[field],
    )


def unit(field: str, language: ReportLanguage | None) -> str:
    return words(
        language,
        *{
            "copiesSold": ("copies", "份", "份"),
            "players": ("players", "人", "人"),
            "owners": ("owners", "人", "人"),
            "avgPlaytime": ("hours", "小时", "小時"),
        }[field],
    )


@dataclass(frozen=True)
class CommercialEvidence:
    key: str
    subject: GamalyticSubjectPresentation
    field: str
    exact: str
    display: str
    locator: str


def evidence_rows(layout: _Layout) -> tuple[CommercialEvidence, ...]:
    value = layout.p.commercial
    if value is None:
        return ()
    rows: list[CommercialEvidence] = []
    language = layout.p.report_language
    for slot in value.presentation.phases:
        for subject in slot.material.subjects if slot.material else ():
            for metric in subject.metrics:
                suffix = " " + unit(metric.estimate.field, language)
                rows.append(
                    CommercialEvidence(
                        metric.evidence_id,
                        subject,
                        metric.estimate.field,
                        str(metric.estimate.value) + suffix,
                        rounded(metric.estimate.value, 2).rstrip("0").rstrip(".")
                        + suffix,
                        metric.locator,
                    )
                )
            if subject.description:
                description = subject.description
                rows.append(
                    CommercialEvidence(
                        description.evidence_id,
                        subject,
                        "description",
                        description.text,
                        description.text,
                        description.locator,
                    )
                )
            if subject.countries:
                countries = subject.countries
                rows.append(
                    CommercialEvidence(
                        countries.evidence_id,
                        subject,
                        "countryData",
                        "",
                        "",
                        countries.locator,
                    )
                )
    return tuple(rows)


def _subject(layout: _Layout, subject: GamalyticSubjectPresentation) -> str:
    if layout.p.strategy:
        for item in layout.p.strategy.scope.subjects:
            if item.subject_id == subject.subject_id:
                return item.title
    if subject.source:
        return subject.source.name or f"Steam app {subject.source.steam_app_id}"
    if layout.p.commercial:
        for slot in layout.p.commercial.presentation.phases:
            for index, saved_subject in enumerate(
                slot.material.subjects if slot.material else ()
            ):
                if saved_subject.subject_id == subject.subject_id:
                    if slot.phase == "commercial_target":
                        return layout.p.title
                    return (
                        words(
                            layout.p.report_language,
                            "Reference game",
                            "参考游戏",
                            "參考遊戲",
                        )
                        + f" {index + 1}"
                    )
    return words(layout.p.report_language, "Saved subject", "已保存主体", "已儲存主體")


def _subject_tail(subject: GamalyticSubjectPresentation) -> float:
    # Reserve the short metric rows, description link and dated coverage note
    # below the game name, using the renderer's line spacing and paragraph gap.
    sizes = [11] * len(subject.metrics)
    if subject.description:
        sizes.append(10)
    if subject.source or subject.field_gaps:
        sizes.append(9)
    return max(60.0, sum(size * 1.46 + 9 for size in sizes))


def section(layout: _Layout, section_id: str) -> None:
    value = layout.p.commercial
    if value is None or section_id != COMMERCIAL_CHAPTER:
        return
    language = layout.p.report_language
    layout.paragraph(
        words(
            language,
            "Gamalytic estimates cover Steam. Sales count direct store purchases. "
            "Owners include people who activated a key. Players are owners who played "
            "at least once. Average playtime measures hours played. Completion time "
            "requires separate evidence.",
            "Gamalytic 估算 Steam 上的游戏表现。销量只计直接购买的份数。"
            "拥有者包括通过激活码取得游戏的人，玩家指至少玩过一次的拥有者。"
            "平均游玩时长按小时计，通关用时另需资料。",
            "Gamalytic 估算 Steam 上的遊戲表現。銷量只計直接購買的份數。"
            "擁有者包括透過序號啟用遊戲的人，玩家指至少玩過一次的擁有者。"
            "平均遊玩時數以小時計，通關時間另需資料。",
        )
    )
    layout.paragraph(
        words(
            language,
            "No common as-of date or geographic coverage was supplied. Snapshots "
            "do not establish growth, profit or contemporaneous rankings. Display "
            "values use at most two decimals; exact values are in the appendix.",
            "供应商未提供统一统计截止日期及地区范围。这些快照不能证明增长、利润或同期排名。显示值最多两位小数，确切值见附录。",
            "供應商未提供統一統計截止日期及地區範圍。這些快照不能證明成長、利潤或同期排名。"
            "顯示值最多兩位小數，確切值見附錄。",
        ),
        size=9,
        color="#536A79",
    )
    rows = evidence_rows(layout)
    if any(
        subject.field_gaps
        for slot in value.presentation.phases
        for subject in (slot.material.subjects if slot.material else ())
    ):
        layout.paragraph(
            words(
                language,
                "Missing fields are identified in the coverage notes. Revenue is not "
                "displayed without a verified currency.",
                "缺失字段列于覆盖说明；货币单位未确认的收入不展示为金额。",
                "缺失欄位列於涵蓋說明；貨幣單位未確認的收入不顯示為金額。",
            ),
            size=9,
            color="#536A79",
        )
    numbers = {row.key: index for index, row in enumerate(rows, 1)}
    for slot in value.presentation.phases:
        layout.paragraph(
            words(language, "Selected game", "目标游戏", "目標遊戲")
            if slot.phase == "commercial_target"
            else words(language, "Comparison context", "比较参考", "比較參考"),
            size=13,
            keep_after=(
                12 * 1.46 + 9 + _subject_tail(slot.material.subjects[0])
                if slot.material and slot.material.subjects
                else 60
            ),
        )
        if slot.material is None:
            layout.paragraph(
                words(
                    language,
                    "No material from this planned part has been saved. "
                    "Check task status in the library.",
                    "计划中的这部分资料尚未保存，任务状态可在资料库查看。",
                    "計畫中的這部分資料尚未儲存，任務狀態可在資料庫查看。",
                )
            )
            continue
        if slot.material.discovery_unavailable:
            layout.paragraph(
                words(
                    language,
                    "No verified comparison subjects were available.",
                    "没有可用的已确认比较主体。",
                    "沒有可用的已確認比較主體。",
                )
            )
        for subject in slot.material.subjects:
            layout.paragraph(
                _subject(layout, subject), size=12, keep_after=_subject_tail(subject)
            )
            if subject.state != "available":
                message = (
                    (
                        "The permitted retention period has ended.",
                        "获准保管期限已结束。",
                        "獲准保管期限已結束。",
                    )
                    if subject.reason == "retention_expired"
                    else (
                        "Not permitted for PDF export.",
                        "这部分资料未获准导出 PDF。",
                        "這部分資料未獲准匯出 PDF。",
                    )
                    if subject.reason == "purpose_withheld"
                    else (
                        "Source result could not be confirmed.",
                        "未能确认来源返回结果。",
                        "未能確認來源回傳結果。",
                    )
                    if subject.reason == "collection_result_unknown"
                    else (
                        "This source could not be collected. "
                        "Other saved evidence remains available.",
                        "该来源未能完成采集，其他已保存证据仍可阅读。",
                        "該來源未能完成採集，其他已儲存證據仍可閱讀。",
                    )
                    if subject.state == "failed"
                    else (
                        "No usable material was saved. "
                        "Other evidence remains available.",
                        "没有可用的已保存资料，其他证据仍可阅读。",
                        "沒有可用的已儲存資料，其他證據仍可閱讀。",
                    )
                )
                layout.paragraph(words(language, *message))
            for row in rows:
                if row.subject != subject:
                    continue
                if row.field == "countryData":
                    if value.presentation.audience is not None:
                        continue
                    assert subject.countries is not None
                    layout.paragraph(
                        _subject(layout, subject)
                        + " · "
                        + field_label(row.field, language)
                        + f" [G{numbers[row.key]}]",
                        size=11,
                        keep_after=160 + 25 * len(subject.countries.outcome.rows),
                        destination="commercial-evidence-" + row.key,
                    )
                    country_table(layout, subject.countries)
                elif row.field == "description":
                    layout.paragraph(
                        words(
                            language,
                            "Supplier short description (appendix)",
                            "供应商短描述（附录）",
                            "供應商短描述（附錄）",
                        )
                        + f" [G{numbers[row.key]}]",
                        size=10,
                        color=layout.accent,
                        destination="commercial-evidence-" + row.key,
                    )
                else:
                    layout.paragraph(
                        field_label(row.field, language)
                        + ": "
                        + row.display
                        + f" [G{numbers[row.key]}]",
                        destination="commercial-evidence-" + row.key,
                    )
            notes = []
            if subject.source:
                notes.append(
                    words(language, "Retrieved: ", "采集时间：", "擷取時間：")
                    + reader_timestamp(subject.source.retrieved_at)
                )
            if subject.field_gaps:
                notes.append(
                    words(
                        language,
                        "Coverage notes (appendix)",
                        "覆盖说明（附录）",
                        "涵蓋說明（附錄）",
                    )
                )
            if notes:
                layout.paragraph(
                    " · ".join(notes),
                    size=9,
                    color=layout.accent if subject.field_gaps else "#536A79",
                    destination="commercial-coverage" if subject.field_gaps else None,
                )


def evidence(layout: _Layout) -> None:
    value = layout.p.commercial
    if value is None:
        return
    language = layout.p.report_language
    layout.heading(
        words(
            language,
            "Commercial sources and coverage",
            "商业数据来源与覆盖",
            "商業資料來源與涵蓋",
        ),
        key="commercial-coverage",
        keep_after=80,
    )
    layout.paragraph(
        words(
            language,
            "These are supplier estimates and original short descriptions. "
            "Descriptions are not complete store text or independent player testimony. "
            "No missing value is replaced with zero.",
            "这些内容是供应商估算及原文短描述。短描述不是完整商店介绍或独立玩家证词；缺失值不补零。",
            "這些內容是供應商估算及原文短描述。短描述不是完整商店介紹或獨立玩家證詞；"
            "缺失值不補零。",
        ),
        size=10,
    )
    for slot in value.presentation.phases:
        for subject in slot.material.subjects if slot.material else ():
            if subject.field_gaps:
                layout.paragraph(_subject(layout, subject), size=11, keep_after=28)
                # Exact fields identify retained omissions without invented units.
                for gap in subject.field_gaps:
                    if gap.reason == "currency_unverified":
                        explanation = words(
                            language,
                            "currency unverified",
                            "货币单位未确认",
                            "貨幣單位未確認",
                        )
                    elif gap.reason == "purpose_withheld":
                        explanation = words(
                            language,
                            "not permitted for this use",
                            "当前用途未获许可",
                            "目前用途未獲許可",
                        )
                    else:
                        explanation = words(
                            language,
                            "no usable retained value",
                            "未保留可用值",
                            "未保留可用值",
                        )
                    layout.paragraph(gap.field + ": " + explanation, size=9)
    indexed = tuple(enumerate(evidence_rows(layout), 1))
    subjects = {row.subject.subject_id: row.subject for _, row in indexed}
    layout.paragraph(
        words(
            language,
            "Provider as-of date and geographic coverage: not supplied.",
            "供应商统计截止日期及地区范围：未提供。",
            "供應商統計截止日期及地區範圍：未提供。",
        ),
        size=9,
    )
    for subject in subjects.values():
        source = subject.source
        assert source is not None
        layout.paragraph(
            _subject(layout, subject) + f" · Steam app {source.steam_app_id}",
            size=12,
            keep_after=100,
        )
        layout.paragraph(
            "Gamalytic · " + reader_timestamp(source.retrieved_at),
            size=9,
            color="#536A79",
            after=5,
            keep_after=65,
        )
        if not layout.p.saved_evidence_url:
            layout.paragraph(
                source.snapshot_sha256, size=8, color="#536A79", keep_after=45
            )
        for index, row in indexed:
            if row.subject.subject_id != subject.subject_id:
                continue
            layout.paragraph(
                f"[G{index}] "
                + (
                    _subject(layout, subject) + " · "
                    if row.field == "countryData"
                    else ""
                )
                + field_label(row.field, language),
                size=10,
                keep_after=(
                    160 + 25 * len(subject.countries.outcome.rows)
                    if row.field == "countryData" and subject.countries
                    else 40
                ),
                after=4,
                destinations=("commercial-evidence-" + row.key,),
            )
            if row.field == "countryData":
                assert subject.countries is not None
                country_table(layout, subject.countries, exact=True)
                if value.presentation.audience is not None:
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
                    )
            else:
                layout.paragraph(row.exact, after=4, keep_after=18)
            if not layout.p.saved_evidence_url:
                layout.paragraph(row.locator, size=8, color="#536A79", after=12)
        layout.paragraph(
            words(
                language,
                "Return to scale and play investment",
                "返回规模与游玩投入",
                "返回規模與遊玩投入",
            ),
            size=9,
            color=layout.accent,
            destination=COMMERCIAL_CHAPTER,
            after=16,
        )
