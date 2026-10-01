"""Canonical Auth0 identity origins and separately pinned tenant transport."""

import re
from urllib.parse import urlsplit

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def auth0_origin(value: str, *, tenant: bool = False) -> str:
    """Validate configuration only; never resolve, infer or normalize an issuer."""
    try:
        if (
            type(value) is not str
            or not 1 <= len(value) <= 2048
            or not value.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in value)
        ):
            raise ValueError
        parsed = urlsplit(value)
        host = parsed.hostname
        if (
            parsed.scheme != "https"
            or parsed.path != "/"
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
            or parsed.port is not None
            or host is None
            or len(host) > 253
            or parsed.netloc != host
            or re.fullmatch(rf"{_LABEL}(?:\.{_LABEL})+", host) is None
            or not any(c.isalpha() for c in host.rsplit(".", 1)[1])
            or value != "https://" + host + "/"
            or (tenant and not host.endswith(".auth0.com"))
        ):
            raise ValueError
    except ValueError:
        raise ValueError("Auth0 origin configuration invalid.") from None
    return value
