"""Pure exact classifier for the sole eligible Steam age-check redirect."""

from __future__ import annotations

import re
from typing import Literal
from urllib.parse import urljoin, urlsplit

from game_market_intel.sources.steam_store_html import UINT32_MAX
from game_market_intel.sources.steam_store_transport import STEAM_STORE_HOST

SteamStoreRedirectCategory = Literal[
    "source_age_gate_required",
    "source_redirect_rejected",
]

ELIGIBLE_STEAM_AGE_GATE_STATUSES = frozenset({301, 302, 303, 307, 308})
MAX_LOCATION_BYTES = 2_048
_AGE_GATE_PATH = re.compile(r"^/agecheck/app/([1-9][0-9]{0,9})/$", re.ASCII)


def classify_steam_store_redirect(
    status_code: int,
    location_headers: tuple[str, ...],
    steam_app_id: int,
) -> SteamStoreRedirectCategory:
    """Return the one eligible category without following or reading a redirect."""

    rejected: SteamStoreRedirectCategory = "source_redirect_rejected"
    if status_code not in ELIGIBLE_STEAM_AGE_GATE_STATUSES:
        return rejected
    if type(steam_app_id) is not int or not 1 <= steam_app_id <= UINT32_MAX:
        return rejected
    if len(location_headers) != 1:
        return rejected
    location = location_headers[0]
    if not location or not location.isascii():
        return rejected
    encoded = location.encode("ascii", "strict")
    if len(encoded) > MAX_LOCATION_BYTES or any(
        byte < 0x20 or byte == 0x7F for byte in encoded
    ):
        return rejected
    if location.startswith("//"):
        return rejected
    if location.startswith("/"):
        resolved = urljoin(
            f"https://{STEAM_STORE_HOST}/app/{steam_app_id}/",
            location,
        )
    else:
        parsed_absolute = urlsplit(location)
        if not parsed_absolute.scheme or not parsed_absolute.netloc:
            return rejected
        resolved = location
    try:
        parsed = urlsplit(resolved)
        if (
            parsed.scheme != "https"
            or parsed.netloc != STEAM_STORE_HOST
            or parsed.hostname != STEAM_STORE_HOST
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
            or parsed.query
            or parsed.fragment
            or "%" in parsed.path
            or "\\" in parsed.path
            or "//" in parsed.path
        ):
            return rejected
    except ValueError:
        return rejected
    matched = _AGE_GATE_PATH.fullmatch(parsed.path)
    if matched is None:
        return rejected
    redirected_app_id = int(matched.group(1), 10)
    if redirected_app_id > UINT32_MAX or redirected_app_id != steam_app_id:
        return rejected
    return "source_age_gate_required"
