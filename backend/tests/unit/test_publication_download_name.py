"""Game names survive downloads without path, header or control injection."""

from urllib.parse import unquote

import pytest

from game_market_intel.publication.download_name import pdf_disposition, pdf_filename

REPORT = "report-9b5ece12c1ff"
GENERATED = "2026-10-01T01:19:27.933024+00:00"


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
def test_portable_title_language_and_generation_date(title: str, expected: str) -> None:
    name = f"GameMarketLens-{expected}-English-2026-10-01.pdf"
    assert pdf_filename(title, GENERATED) == name
    header = pdf_disposition(title, REPORT, GENERATED)
    prefix = f"attachment; filename=\"GameMarketLens-{REPORT}.pdf\"; filename*=UTF-8''"
    assert header.startswith(prefix)
    assert header.isascii() and "\r" not in header and "\n" not in header
    assert unquote(header[len(prefix) :]) == name


@pytest.mark.parametrize("report_id", ["../x", "report-abc", "report-" + "A" * 12])
def test_rejects_noncanonical_report_identifier(report_id: str) -> None:
    with pytest.raises(ValueError):
        pdf_disposition("Game", report_id, GENERATED)


def test_localized_labels_and_utc_generation_date() -> None:
    assert pdf_filename("Game", GENERATED, "original") == (
        "GameMarketLens-Game-Original-2026-10-01.pdf"
    )
    timestamp = "2026-10-01T00:30:00+02:00"
    assert pdf_filename("Game", timestamp) == (
        "GameMarketLens-Game-English-2026-09-30.pdf"
    )
    assert pdf_filename("悟空", GENERATED, "zh-CN") == (
        "GameMarketLens-悟空-简体中文-2026-10-01.pdf"
    )
    assert pdf_filename("悟空", GENERATED, "zh-TW") == (
        "GameMarketLens-悟空-繁體中文-2026-10-01.pdf"
    )


@pytest.mark.parametrize("timestamp", ["invalid", "2026-10-01", "2026-02-31T00:00:00Z"])
def test_rejects_invalid_generation_date(timestamp: str) -> None:
    with pytest.raises(ValueError):
        pdf_filename("Game", timestamp)
