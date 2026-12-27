"""Check the installed web and Worker stack against the same release metadata."""

import re
from collections.abc import Iterable
from importlib.metadata import requires, version

_REQUIRED = {"fastapi", "starlette", "sqlalchemy", "httpx", "openai", "psycopg"}


def verify(declarations: Iterable[str]) -> dict[str, str]:
    """Use only exact, unconditional project pins for these runtime packages."""
    from psycopg import pq

    pins: dict[str, str] = {}
    for declaration in declarations:
        spec = declaration.strip().lower()
        package = re.match(r"[a-z0-9._-]+", spec)
        if not package or package[0] not in _REQUIRED:
            continue
        name = package[0]
        label = "psycopg[binary]" if name == "psycopg" else name
        match = re.fullmatch(re.escape(label) + r"\s*==\s*([0-9]+(?:\.[0-9]+)+)", spec)
        if not match or name in pins:
            raise ValueError("Ambiguous runtime pin.")
        pins[name] = match[1]
    if pins.keys() != _REQUIRED:
        raise ValueError("Incomplete runtime pins.")
    pins["psycopg-binary"] = pins["psycopg"]
    if pq.__impl__ != "binary" or any(version(k) != v for k, v in pins.items()):
        raise ValueError("Runtime dependency mismatch.")
    return pins


def attest() -> dict[str, str]:
    """Read the installed application metadata before starting a hosted process."""
    try:
        return verify(requires("game-market-intelligence-agent") or ())
    except Exception:
        raise ValueError("Runtime dependency check failed.") from None
