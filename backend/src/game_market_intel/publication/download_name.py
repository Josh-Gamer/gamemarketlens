"""Portable game-named downloads; canonical report identifiers stay in the name."""

import re
import unicodedata
from urllib.parse import quote


def pdf_filename(title: str, report_id: str) -> str:
    if re.fullmatch(r"report-[0-9a-f]{12}", report_id) is None:
        raise ValueError("Invalid report identifier.")
    cleaned = "".join(
        ch
        for ch in unicodedata.normalize("NFKC", title)
        if not unicodedata.category(ch).startswith("C") and ch not in '<>:"/\\|?*'
    )
    label = " ".join(cleaned.split()).strip(". -")[:64].rstrip(". -") or "Untitled"
    return f"GameMarketLens-{label}-{report_id}.pdf"


def pdf_disposition(title: str, report_id: str) -> str:
    filename = pdf_filename(title, report_id)
    return (
        f'attachment; filename="GameMarketLens-{report_id}.pdf"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
