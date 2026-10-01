"""Disabled-by-default independent password check configuration."""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

REVALIDATION_KEYS = (
    "GMI_BFF_PASSWORD_REVALIDATION_MODE",
    "GMI_BFF_PASSWORD_REVALIDATION_CLIENT_ID",
    "GMI_BFF_PASSWORD_REVALIDATION_CLIENT_SECRET",
    "GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL",
)
REVALIDATION_TENANT_KEY = "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER"


@dataclass(frozen=True, slots=True, repr=False)
class PasswordRevalidationConfiguration:
    management: ManagementConfiguration
    database_url: SecretStr


def revalidation_configuration(
    source: Mapping[str, str], values: Mapping[str, str]
) -> PasswordRevalidationConfiguration | None:
    mode = source.get(REVALIDATION_KEYS[0], "disabled")
    if mode == "disabled":
        return None
    if mode != "candidate":
        raise ValueError("Password revalidation configuration invalid.")
    selected: list[str] = []
    for key, maximum in zip(REVALIDATION_KEYS[1:], (128, 4096, 4096)):
        value = source.get(key)
        if (
            type(value) is not str
            or not 1 <= len(value) <= maximum
            or not value.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in value)
        ):
            raise ValueError("Password revalidation configuration invalid.")
        selected.append(value)
    client_id, secret, url = selected
    if client_id == values["GMI_BFF_CLIENT_ID"] or any(
        secret == value
        for key, value in values.items()
        if key.endswith(("_KEY", "_KEYS", "_SECRET"))
    ):
        raise ValueError("Independent Management credentials are required.")
    parsed = parse_postgresql_url(SecretStr(url))
    primary = tuple(
        parse_postgresql_url(SecretStr(values[key]))
        for key in (
            "GMI_BFF_AUTHENTICATED_DATABASE_URL",
            "GMI_BFF_PREAUTH_DATABASE_URL",
            "GMI_BFF_AUTH_DATABASE_URL",
        )
    )
    if (
        not parsed.username
        or not parsed.password
        or parsed.username in {p.username for p in primary}
        or any(
            (parsed.host, parsed.port or 5432, parsed.database)
            != (p.host, p.port or 5432, p.database)
            for p in primary
        )
        or set(parsed.query) - {"sslmode", "connect_timeout"}
        or parsed.query.get("connect_timeout") != "5"
        or parsed.query.get("sslmode")
        not in {"disable", "require", "verify-ca", "verify-full"}
    ):
        raise ValueError("Independent password database binding invalid.")
    return PasswordRevalidationConfiguration(
        ManagementConfiguration(
            values["GMI_BFF_ISSUER"],
            values["GMI_BFF_CONNECTION_NAME"],
            client_id,
            SecretStr(secret),
            tenant_issuer=source.get(REVALIDATION_TENANT_KEY),
        ),
        SecretStr(url),
    )
