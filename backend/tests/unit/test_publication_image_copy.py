"""Generic missing-image reader copy must not invent a permission cause."""

from __future__ import annotations

import io

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.image_copy import image_status
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import NOW, canonical


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        (
            None,
            "No game images are available for this report. "
            "The complete text report is retained.",
        ),
        (
            "en",
            "No game images are available for this report. "
            "The complete text report is retained.",
        ),
        ("zh-CN", "无游戏图片：此报告暂无可用图片，完整文字报告仍保留。"),
        ("zh-TW", "無遊戲圖片：此報告暫無可用圖片，完整文字報告仍保留。"),
    ],
)
def test_unavailable_image_notice_preserves_internal_status_and_no_requests(
    language: ReportLanguage | None, expected: str
) -> None:
    assets = AssetBundle()
    assert image_status(language, assets.status) == expected
    assert assets.status == "No game images: presentation access is not active."
    assert assets.images == ()
    assert assets.requests == ()
    assert (
        image_status(language, "Unknown supplier notice") == "Unknown supplier notice"
    )


@pytest.mark.parametrize(
    ("language", "permission_note", "copyright_note", "obsolete"),
    [
        (
            "en",
            "Image retention follows the report's applicable image permission. "
            "Exporting does not extend that permission or guarantee recovery of "
            "unsaved image bytes.",
            "it is not asserted to own all image copyrights",
            "Later exports may receive different assets",
        ),
        (
            "zh-CN",
            "图片保留遵循报告适用的图片许可。导出不会延长该许可，也不保证恢复"
            "未保存的图片文件。",
            "不代表其拥有全部图片版权",
            "后续导出可能获取不同图片",
        ),
        (
            "zh-TW",
            "圖片保留遵循報告適用的圖片許可。匯出不會延長該許可，也不保證復原"
            "未儲存的圖片檔案。",
            "不代表其擁有全部圖片著作權",
            "後續匯出可能取得不同圖片",
        ),
    ],
)
def test_rendered_artwork_provenance_does_not_imply_new_acquisition_or_renewal(
    language: ReportLanguage,
    permission_note: str,
    copyright_note: str,
    obsolete: str,
) -> None:
    publication = from_joint(canonical("rich-artwork"), exported_at=NOW)
    publication = publication.model_copy(update={"report_language": language})
    pdf = PdfReader(io.BytesIO(render_pdf(publication)))
    text = "".join(pdf.pages[-1].extract_text().split())
    assert "".join(permission_note.split()) in text
    assert "".join(copyright_note.split()) in text
    assert "".join(obsolete.split()) not in text
