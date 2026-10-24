"""Pure public-link validation shared by source and publication boundaries."""

from urllib.parse import parse_qsl, urlsplit

from game_market_intel.sources.itad_projection import safe_url


def public_link(value: str) -> str:
    safe_url(value)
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
