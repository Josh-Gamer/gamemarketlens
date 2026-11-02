"""Pure public-link validation shared by source and publication boundaries."""

import re
from urllib.parse import parse_qsl, urlsplit

from game_market_intel.sources.itad_projection import safe_url


def public_link(value: str) -> str:
    # Steam News uses feed names in this exact HTTPS route. Permit only encoded
    # spaces there; other hosts, paths, escapes and private parameters keep their
    # existing checks. The substituted string is validation-only, never returned.
    checked = value
    if isinstance(value, str) and re.fullmatch(
        r"https://steamstore-a\.akamaihd\.net/news/externalpost/"
        r"(?:[A-Za-z0-9.,_~-]|%20){1,160}/[0-9]{1,20}",
        value,
    ):
        checked = value.replace("%20", "_")
    safe_url(checked)
    parts = urlsplit(value)
    host = parts.hostname or ""
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("Publication link is not public.")
    import ipaddress

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not ip.is_global:
            raise ValueError("Publication link is not public.")
    private_keys = {"token", "access_token", "key", "api_key", "secret", "code"}
    if any(k.casefold() in private_keys for k, _ in parse_qsl(parts.query)):
        raise ValueError("Publication link contains private parameters.")
    return value
