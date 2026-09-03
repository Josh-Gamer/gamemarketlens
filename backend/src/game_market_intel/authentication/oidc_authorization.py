"""Pure standard authorization adaptation for provider-neutral OIDC."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from game_market_intel.authentication.oidc_discovery import (
    ValidatedOidcDiscoveryMetadata,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
)

_ADAPTATION_ERROR = "invalid OIDC authorization adaptation"
_RESERVED_PARAMETERS = frozenset(
    {
        "response_type",
        "client_id",
        "redirect_uri",
        "scope",
        "state",
        "nonce",
        "code_challenge",
        "code_challenge_method",
    }
)


def _invalid_adaptation() -> ValueError:
    return ValueError(_ADAPTATION_ERROR)


def _has_control(value: str) -> bool:
    return any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


class OidcAuthorizationAdaptationOutcome(Enum):
    AVAILABLE = "available"
    CONFIGURATION_UNAVAILABLE = "configuration_unavailable"


@dataclass(frozen=True, slots=True, repr=False)
class OidcAuthorizationRedirectIntent:
    authorization_endpoint: str
    parameters: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        if (
            type(self.authorization_endpoint) is not str
            or not self.authorization_endpoint
            or type(self.parameters) is not tuple
            or not 8 <= len(self.parameters) <= 16
        ):
            raise _invalid_adaptation()
        split = urlsplit(self.authorization_endpoint)
        if (
            split.scheme.casefold() != "https"
            or not split.netloc
            or split.query
            or split.fragment
        ):
            raise _invalid_adaptation()
        provider_count = len(self.parameters) - 8
        names: set[str] = set()
        for index, pair in enumerate(self.parameters):
            if (
                type(pair) is not tuple
                or len(pair) != 2
                or type(pair[0]) is not str
                or type(pair[1]) is not str
                or not pair[0]
                or _has_control(pair[0])
                or _has_control(pair[1])
                or pair[0] in names
            ):
                raise _invalid_adaptation()
            if index < provider_count:
                if (
                    pair[0] in _RESERVED_PARAMETERS
                    or len(pair[0].encode("utf-8")) > 256
                    or len(pair[1].encode("utf-8")) > 1024
                ):
                    raise _invalid_adaptation()
            names.add(pair[0])
        if tuple(name for name, _value in self.parameters[-8:]) != (
            "response_type",
            "client_id",
            "redirect_uri",
            "scope",
            "state",
            "nonce",
            "code_challenge",
            "code_challenge_method",
        ):
            raise _invalid_adaptation()
        if (
            self.parameters[-8][1] != "code"
            or self.parameters[-5][1] != "openid email"
            or self.parameters[-1][1] != "S256"
        ):
            raise _invalid_adaptation()
        probe = self.authorization_endpoint + "?" + urlencode(self.parameters)
        if not probe.isascii() or len(probe) > 4096:
            raise _invalid_adaptation()
        object.__setattr__(self, "parameters", tuple(self.parameters))

    def __repr__(self) -> str:
        return "<OidcAuthorizationRedirectIntent redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcAuthorizationAdaptationResult:
    outcome: OidcAuthorizationAdaptationOutcome
    redirect_intent: OidcAuthorizationRedirectIntent | None

    def __post_init__(self) -> None:
        available = (
            type(self.outcome) is OidcAuthorizationAdaptationOutcome
            and self.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
            and type(self.redirect_intent) is OidcAuthorizationRedirectIntent
        )
        unavailable = (
            type(self.outcome) is OidcAuthorizationAdaptationOutcome
            and self.outcome
            is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
            and self.redirect_intent is None
        )
        if not (available or unavailable):
            raise _invalid_adaptation()

    def __repr__(self) -> str:
        return "<OidcAuthorizationAdaptationResult redacted>"


def _valid_initiation_intent(value: object) -> bool:
    if type(value) is not OidcAuthorizationRequestIntent:
        return False
    try:
        validated = OidcAuthorizationRequestIntent(
            value.provider_issuer,
            value.client_identity,
            value.redirect_uri,
            value.intent,
            value.response_type,
            value.scope,
            value.state,
            value.nonce,
            value.code_challenge,
            value.code_challenge_method,
        )
    except ValueError:
        return False
    return validated == value


def _strict_query_pairs(raw_query: str) -> tuple[tuple[str, str], ...]:
    if type(raw_query) is not str or len(raw_query) > 2048 or not raw_query.isascii():
        raise _invalid_adaptation()
    if not raw_query:
        return ()
    if ";" in raw_query:
        raise _invalid_adaptation()
    index = 0
    while index < len(raw_query):
        if raw_query[index] == "%":
            if (
                index + 2 >= len(raw_query)
                or raw_query[index + 1] not in "0123456789abcdefABCDEF"
                or raw_query[index + 2] not in "0123456789abcdefABCDEF"
            ):
                raise _invalid_adaptation()
            index += 3
        else:
            index += 1
    try:
        parsed = parse_qsl(
            raw_query,
            keep_blank_values=True,
            strict_parsing=True,
            encoding="utf-8",
            errors="strict",
            max_num_fields=8,
            separator="&",
        )
    except (UnicodeError, ValueError):
        raise _invalid_adaptation() from None
    if not 1 <= len(parsed) <= 8:
        raise _invalid_adaptation()
    result: list[tuple[str, str]] = []
    names: set[str] = set()
    for name, value in parsed:
        try:
            name_size = len(name.encode("utf-8"))
            value_size = len(value.encode("utf-8"))
        except UnicodeError:
            raise _invalid_adaptation() from None
        if (
            type(name) is not str
            or type(value) is not str
            or not name
            or not 1 <= name_size <= 256
            or value_size > 1024
            or _has_control(name)
            or _has_control(value)
            or name in names
            or name in _RESERVED_PARAMETERS
        ):
            raise _invalid_adaptation()
        names.add(name)
        result.append((name, value))
    return tuple(result)


def _adapt_authorization_request(
    *,
    metadata: ValidatedOidcDiscoveryMetadata,
    initiation_intent: OidcAuthorizationRequestIntent,
) -> OidcAuthorizationAdaptationResult:
    unavailable = OidcAuthorizationAdaptationResult(
        OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE,
        None,
    )
    if (
        type(metadata) is not ValidatedOidcDiscoveryMetadata
        or not _valid_initiation_intent(initiation_intent)
        or metadata.issuer != initiation_intent.provider_issuer
    ):
        return unavailable
    try:
        if (
            ValidatedOidcDiscoveryMetadata(
                metadata.issuer,
                metadata.authorization_endpoint,
                metadata.token_endpoint,
                metadata.jwks_uri,
            )
            != metadata
        ):
            raise _invalid_adaptation()
        split = urlsplit(metadata.authorization_endpoint)
        existing = _strict_query_pairs(split.query)
        base = urlunsplit((split.scheme, split.netloc, split.path, "", split.fragment))
        standard = (
            ("response_type", "code"),
            ("client_id", initiation_intent.client_identity),
            ("redirect_uri", initiation_intent.redirect_uri),
            ("scope", "openid email"),
            ("state", initiation_intent.state),
            ("nonce", initiation_intent.nonce),
            ("code_challenge", initiation_intent.code_challenge),
            ("code_challenge_method", "S256"),
        )
        parameters = (*existing, *standard)
        if not 8 <= len(parameters) <= 16:
            raise _invalid_adaptation()
        encoded = urlencode(parameters, doseq=False, encoding="utf-8", errors="strict")
        probe = base + "?" + encoded
        if not probe.isascii() or len(probe) > 4096:
            raise _invalid_adaptation()
        redirect = OidcAuthorizationRedirectIntent(base, tuple(parameters))
    except (UnicodeError, ValueError):
        return unavailable
    return OidcAuthorizationAdaptationResult(
        OidcAuthorizationAdaptationOutcome.AVAILABLE,
        redirect,
    )
