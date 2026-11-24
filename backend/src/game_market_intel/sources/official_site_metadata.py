"""Game-site declarations observed in a selected provider record. No network I/O."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlsplit

from game_market_intel.sources.official_web_request import web_host, web_url


def official_host(url: str) -> str | None:
    """Keep the exact public HTTPS URL. Never promote HTTP or follow redirects."""
    try:
        host = web_host(urlsplit(url).hostname or "")
        web_url(url, (host,))
    except ValueError:
        return None
    return host


def https_candidate(declaration: str) -> str | None:
    """Return the exact TLS target to verify. This does not admit a host."""
    if not declaration.startswith("http://") or "#" in declaration:
        return None
    target = "https://" + declaration[len("http://") :]
    if official_host(target) is None:
        return None
    parts = urlsplit(target)
    if not parts.path:
        authority_end = len("https://") + len(parts.netloc)
        target = target[:authority_end] + "/" + target[authority_end:]
    return target if len(target) <= 2048 else None


def igdb_official_sites(
    rows: object, game_id: int, *, include_http_candidates: bool = False
) -> tuple[tuple[int, str], ...]:
    """Keep original declarations and their positions within the selected game."""
    if not isinstance(rows, list) or len(rows) > 32:
        return ()
    selected = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        relation = row.get("type")
        url = row.get("url")
        if (
            type(row.get("game")) is int
            and row["game"] == game_id
            and isinstance(relation, dict)
            and relation.get("type") == "Official Website"
            and isinstance(url, str)
            and (
                official_host(url) is not None
                or (include_http_candidates and https_candidate(url) is not None)
            )
        ):
            selected.append((index, url))
    return tuple(selected)


def steam_website_target(
    href: str, *, include_http_candidates: bool = False
) -> str | None:
    """Read Steam's declared destination without verifying or opening it."""
    if not href or len(href) > 8192:
        return None
    try:
        parts = urlsplit(href)
        if parts.hostname == "steamcommunity.com":
            if (
                not href.startswith("https://steamcommunity.com/linkfilter/?")
                or parts.path != "/linkfilter/"
                or parts.fragment
            ):
                return None
            params = parse_qsl(
                parts.query,
                keep_blank_values=True,
                strict_parsing=True,
                errors="strict",
                max_num_fields=1,
            )
            if len(params) != 1 or params[0][0] != "u":
                return None
            href = params[0][1]
        candidate = https_candidate(href) if include_http_candidates else None
        host = official_host(candidate or href)
        if (
            host is None
            or host == "steamcommunity.com"
            or host.endswith(".steamcommunity.com")
        ):
            return None
    except (UnicodeError, ValueError):
        return None
    return href
