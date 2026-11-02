"""Bounded country tables: exact evidence, readable shares, no inferred remainder."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.reader import rounded
from game_market_intel.research_reports.gamalytic_presentation import (
    GamalyticCountryDistribution,
)

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def country_table(
    layout: _Layout, value: GamalyticCountryDistribution, *, exact: bool = False
) -> None:
    # The renderer imports the chapter; resolve these constants after its setup.
    from game_market_intel.publication.commercial_layout import words
    from game_market_intel.publication.renderer import WIDTH, M

    language = layout.p.report_language
    outcome = value.outcome
    layout.paragraph(
        words(
            language,
            "Supplier estimates for listed countries only; percentages are not "
            "rescaled to 100%. Unlisted countries are not zero. Sample denominator "
            "and measurement period were not supplied.",
            "仅列出供应商提供的国家估计；不重新换算为 100%，未列出的国家不代表零。"
            "来源未提供样本分母及统计期间。",
            "僅列出供應商提供的國家估計；不重新換算為 100%，未列出的國家不代表零。"
            "來源未提供樣本分母及統計期間。",
        ),
        size=9,
        color="#536A79",
        keep_after=50 if outcome.rows else 24,
    )
    if outcome.rows:
        # At most ten rows fit together, including header and scale description.
        # In the appendix the original decimal is retained; bars are body-only.
        layout.ensure(44 + len(outcome.rows) * 25)
        layout.rect(M, layout.y - 17, WIDTH, 25, "#EEF1ED")
        layout.line(
            words(language, "Country code", "国家代码", "國家代碼"),
            M + 8,
            layout.y - 7,
            size=10,
        )
        layout.line(
            words(language, "Estimated player share", "估计玩家占比", "估計玩家占比"),
            M + 100,
            layout.y - 7,
            size=10,
        )
        layout.y -= 32
        for row in outcome.rows:
            amount = str(row.percentage) if exact else rounded(row.percentage, 2)
            layout.line(row.source_code, M + 8, layout.y, size=10)
            layout.line(amount + "%", M + 100, layout.y, size=10)
            if not exact:
                # Same fixed 0-100 scale for every game; zero stays visibly zero.
                layout.rect(M + 220, layout.y + 1, WIDTH - 228, 6, "#EEF1ED")
                layout.rect(
                    M + 220,
                    layout.y + 1,
                    (WIDTH - 228) * float(row.percentage) / 100,
                    6,
                    layout.accent,
                )
            layout.y -= 25
        layout.paragraph(
            words(language, "Exact saved percentages", "确切保存比例", "確切儲存比例")
            if exact
            else words(
                language, "Bar scale: 0-100%", "条形刻度：0–100%", "長條刻度：0–100%"
            ),
            size=8,
            color="#536A79",
        )
    else:
        absent = outcome.reason in ("not_returned", "null", "empty")
        layout.paragraph(
            words(
                language,
                "This snapshot contains no country distribution.",
                "该快照没有国家分布数据。",
                "該快照沒有國家分布資料。",
            )
            if absent
            else words(
                language,
                "The supplied country distribution could not be used. "
                "Other retained estimates remain readable.",
                "来源返回的国家分布无法采用，其他已保存估计仍可阅读。",
                "來源回傳的國家分布無法採用，其他已儲存估計仍可閱讀。",
            ),
            size=10,
        )
    if outcome.omissions:
        count = len(outcome.omissions)
        layout.paragraph(
            words(
                language,
                f"Excluded country entries: {count} (invalid code or percentage).",
                f"{count} 条国家记录因代码或比例无效而未收录。",
                f"{count} 條國家記錄因代碼或比例無效而未收錄。",
            ),
            size=9,
        )
    layout.paragraph(
        words(
            language,
            "Two-letter codes retain source wording. Location does not establish "
            "language demand or the geographic coverage of sales and other metrics.",
            "两字母代码保留来源用语。国家分布不能证明语言需求，"
            "也不代表销量等其他指标的地域覆盖。",
            "兩字母代碼保留來源用語。國家分布不能證明語言需求，"
            "也不代表銷量等其他指標的地域涵蓋。",
        ),
        size=9,
        color="#536A79",
    )
