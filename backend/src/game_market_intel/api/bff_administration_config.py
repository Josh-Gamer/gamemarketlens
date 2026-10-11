"""Explicit, disabled-by-default protected administration configuration.

This selects a dedicated operator connection, never a user grant or an MFA rule.
Runtime catalog/principal admission remains mandatory before the route is served.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from pydantic import SecretStr

from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

ADMINISTRATION_KEYS = (
    "GMI_BFF_ADMINISTRATION_MODE",
    "GMI_BFF_ADMINISTRATION_DATABASE_URL",
)
_ERROR = "Administration configuration is invalid."
_DATABASE_KEYS = (
    "GMI_BFF_AUTHENTICATED_DATABASE_URL",
    "GMI_BFF_PREAUTH_DATABASE_URL",
    "GMI_BFF_AUTH_DATABASE_URL",
    "GMI_BFF_PASSWORD_DATABASE_URL",
    "GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL",
)


@dataclass(frozen=True, slots=True, repr=False)
class AdministrationConfiguration:
    database_url: SecretStr = field(repr=False)

    def __post_init__(self) -> None:
        try:
            if type(self.database_url) is not SecretStr:
                raise ValueError
            raw = self.database_url.get_secret_value()
            if (
                not 1 <= len(raw) <= 4096
                or not raw.isascii()
                or any(ord(char) < 33 or ord(char) > 126 for char in raw)
            ):
                raise ValueError
            url = parse_postgresql_url(self.database_url)
            if (
                not url.host
                or not url.password
                or any(char in url.host for char in ",/\\%")
                or url.username is None
                or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", url.username) is None
                or url.username.startswith("pg_")
                or url.username
                in {
                    "postgres",
                    "gmi_schema_owner",
                    "gmi_operator_function_owner",
                    "gmi_operator_runtime",
                    "gmi_administration_runtime",
                }
                or url.database is None
                or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", url.database) is None
                or set(url.query) - {"sslmode", "connect_timeout"}
                or url.query.get("connect_timeout") != "5"
                or url.query.get("sslmode")
                not in {
                    "disable",
                    "require",
                    "verify-ca",
                    "verify-full",
                }
            ):
                raise ValueError
        except Exception:
            raise ValueError(_ERROR) from None

    def __repr__(self) -> str:
        return "AdministrationConfiguration()"


def administration_configuration(
    source: Mapping[str, str], ordinary: Mapping[str, str]
) -> AdministrationConfiguration | None:
    """Freeze explicit inputs; do not inspect credentials while disabled."""
    mode = source.get(ADMINISTRATION_KEYS[0], "disabled")
    if type(mode) is not str:
        raise ValueError(_ERROR)
    if mode == "disabled":
        return None
    if mode != "candidate":
        raise ValueError(_ERROR)
    try:
        raw = source.get(ADMINISTRATION_KEYS[1])
        if type(raw) is not str:
            raise ValueError
        configured = AdministrationConfiguration(SecretStr(raw))
        operator = parse_postgresql_url(configured.database_url)
        for name in _DATABASE_KEYS:
            value = ordinary.get(name) if name in ordinary else source.get(name)
            if value is None and name not in _DATABASE_KEYS[:3]:
                continue
            if type(value) is not str:
                raise ValueError
            other = parse_postgresql_url(SecretStr(value))
            if operator.username == other.username or (
                operator.host,
                operator.port or 5432,
                operator.database,
            ) != (other.host, other.port or 5432, other.database):
                raise ValueError
        return configured
    except Exception:
        raise ValueError(_ERROR) from None
