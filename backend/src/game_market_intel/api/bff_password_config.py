"""Finite opt-in recovery settings; disabled mode never reads its secret fields."""

from __future__ import annotations

import base64
import re
from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import SecretStr

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

PASSWORD_CONFIGURATION_LIMITS = {
    "GMI_BFF_PASSWORD_RECOVERY_MODE": 9,
    "GMI_BFF_PASSWORD_TENANT": 128,
    "GMI_BFF_PASSWORD_KEY_ID": 32,
    "GMI_BFF_PASSWORD_HMAC_KEY": 43,
    "GMI_BFF_PASSWORD_DATABASE_URL": 4096,
}


@dataclass(frozen=True, slots=True, repr=False)
class PasswordRecoveryConfiguration:
    notification: PasswordChangeConfiguration
    database_url: SecretStr

    def __repr__(self) -> str:
        return "PasswordRecoveryConfiguration()"


def password_configuration(
    source: Mapping[str, str],
    values: Mapping[str, str],
) -> PasswordRecoveryConfiguration | None:
    mode = source.get("GMI_BFF_PASSWORD_RECOVERY_MODE", "disabled")
    if type(mode) is not str or mode not in ("disabled", "candidate"):
        raise ValueError("Password recovery configuration invalid.")
    if mode == "disabled":
        return None
    fields: dict[str, str] = {}
    for name, limit in PASSWORD_CONFIGURATION_LIMITS.items():
        if name.endswith("_MODE"):
            continue
        value = source.get(name)
        if (
            type(value) is not str
            or not 1 <= len(value) <= limit
            or value != value.strip()
            or not value.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in value)
        ):
            raise ValueError("Password recovery configuration invalid.")
        fields[name] = value
    encoded = fields["GMI_BFF_PASSWORD_HMAC_KEY"]
    if re.fullmatch(r"[A-Za-z0-9_-]{43}", encoded) is None:
        raise ValueError("Password recovery key encoding invalid.")
    key = base64.b64decode(encoded + "=", altchars=b"-_", validate=True)
    if len(key) != 32 or base64.urlsafe_b64encode(key).rstrip(b"=").decode() != encoded:
        raise ValueError("Password recovery key encoding invalid.")
    if any(
        encoded in value
        for name, value in values.items()
        if name.endswith(("_KEYS", "_KEY", "_SECRET"))
    ):
        raise ValueError("Password recovery key must be independent.")
    secret_url = SecretStr(fields["GMI_BFF_PASSWORD_DATABASE_URL"])
    receiver = parse_postgresql_url(secret_url)
    primary = tuple(
        parse_postgresql_url(SecretStr(values[name]))
        for name in (
            "GMI_BFF_AUTHENTICATED_DATABASE_URL",
            "GMI_BFF_PREAUTH_DATABASE_URL",
            "GMI_BFF_AUTH_DATABASE_URL",
        )
    )
    if (
        not receiver.username
        or not receiver.password
        or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", receiver.username) is None
        or receiver.username in {url.username for url in primary}
        or receiver.username in {"postgres", "gmi_schema_owner", "gmi_operator_runtime"}
        or any(
            (receiver.host, receiver.port or 5432, receiver.database)
            != (url.host, url.port or 5432, url.database)
            for url in primary
        )
        or set(receiver.query) - {"sslmode", "connect_timeout"}
        or receiver.query.get("sslmode")
        not in {"disable", "require", "verify-ca", "verify-full"}
        or receiver.query.get("connect_timeout") != "2"
    ):
        raise ValueError("Password recovery database binding invalid.")
    return PasswordRecoveryConfiguration(
        PasswordChangeConfiguration(
            issuer=values["GMI_BFF_ISSUER"],
            target_origin=values["GMI_BFF_EXPECTED_ORIGIN"],
            tenant=fields["GMI_BFF_PASSWORD_TENANT"],
            connection_id=values["GMI_BFF_CONNECTION_ID"],
            key_id=fields["GMI_BFF_PASSWORD_KEY_ID"],
            key=key,
        ),
        secret_url,
    )
