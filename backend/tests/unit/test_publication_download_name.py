"""Game names survive downloads without path, header or control injection."""

from urllib.parse import unquote

import pytest

from game_market_intel.publication.download_name import pdf_disposition, pdf_filename

REPORT = "report-9b5ece12c1ff"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("007 First Light", "007 First Light"),
        ("黑神话：悟空", "黑神话悟空"),
        ("黑神話：悟空", "黑神話悟空"),
        ("  A   game  ", "A game"),
        ("../A\\B:<C>|D?*\r\n", "ABCD"),
        ("\u202eGame\u0000", "Game"),
        (". - ", "Untitled"),
        ("ＡＢＣ", "ABC"),
        ("遊" * 80, "遊" * 64),
        ("😀" * 80, "😀" * 64),
    ],
)
def test_portable_title_and_original_identifier(title: str, expected: str) -> None:
    name = f"GameMarketLens-{expected}-{REPORT}.pdf"
    assert pdf_filename(title, REPORT) == name
    header = pdf_disposition(title, REPORT)
    prefix = f"attachment; filename=\"GameMarketLens-{REPORT}.pdf\"; filename*=UTF-8''"
    assert header.startswith(prefix)
    assert header.isascii() and "\r" not in header and "\n" not in header
    assert unquote(header[len(prefix) :]) == name


@pytest.mark.parametrize("report_id", ["../x", "report-abc", "report-" + "A" * 12])
def test_rejects_noncanonical_report_identifier(report_id: str) -> None:
    with pytest.raises(ValueError):
        pdf_filename("Game", report_id)
