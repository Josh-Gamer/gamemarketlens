"""Portable filenames use the game, actual report language and generation date."""

import re
import unicodedata
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote


def pdf_filename(
    title: str,
    generated_at: str,
    language: Literal["en", "zh-CN", "zh-TW", "original"] = "en",
) -> str:
    generated = datetime.fromisoformat(generated_at)
    if generated.tzinfo is None:
        raise ValueError("Report timestamp requires a timezone.")
    date = generated.astimezone(UTC).date().isoformat()
    languages = {
        "en": "English",
        "zh-CN": "简体中文",
        "zh-TW": "繁體中文",
        "original": "Original",
    }
    if language not in languages:
        raise ValueError("Invalid report language.")
    cleaned = "".join(
        ch
        for ch in unicodedata.normalize("NFKC", title)
        if not unicodedata.category(ch).startswith("C") and ch not in '<>:"/\\|?*'
    )
    label = " ".join(cleaned.split()).strip(". -")[:64].rstrip(". -") or "Untitled"
    return f"GameMarketLens-{label}-{languages[language]}-{date}.pdf"


def pdf_disposition(
    title: str,
    report_id: str,
    generated_at: str,
    language: Literal["en", "zh-CN", "zh-TW", "original"] = "en",
) -> str:
    if re.fullmatch(r"report-[0-9a-f]{12}", report_id) is None:
        raise ValueError("Invalid report identifier.")
    filename = pdf_filename(title, generated_at, language)
    return (
        f'attachment; filename="GameMarketLens-{report_id}.pdf"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
