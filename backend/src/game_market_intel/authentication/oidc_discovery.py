"""Validated OIDC discovery, JWKS policy, and bounded metadata caches."""

from __future__ import annotations

import asyncio
import base64
import ipaddress
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from enum import Enum
from urllib.parse import SplitResult, urlsplit

from game_market_intel.authentication.oidc_http import (
    _OPERATION_TIMEOUT_SECONDS,
    _USER_AGENT,
    OidcHttpClient,
    OidcHttpOutcome,
    OidcHttpRequest,
    OidcHttpResource,
    OidcHttpResponse,
    OidcHttpResponseHeaders,
)
from game_market_intel.authentication.oidc_json import _parse_oidc_json_object

_DISCOVERY_ERROR = "invalid OIDC metadata"
_MAX_URI_BYTES = 2048
_MAX_CACHE_SECONDS = 6 * 60 * 60
_FALLBACK_CACHE_SECONDS = 5 * 60
_MAX_AGE = 2147483647
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?").fullmatch
_KID_CHARACTERS = frozenset(chr(value) for value in range(0x21, 0x7F))
_BASE64URL = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
)
_PRIVATE_RSA_MEMBERS = frozenset({"d", "p", "q", "dp", "dq", "qi", "oth"})
_URL_BEARING_MEMBERS = frozenset({"jku", "x5u"})


def _invalid_metadata() -> ValueError:
    return ValueError(_DISCOVERY_ERROR)


def _has_control(value: str) -> bool:
    return any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


def _valid_registered_name(host: str) -> bool:
    if (
        not host
        or not host.isascii()
        or host != host.lower()
        or len(host) > 253
        or host == "localhost"
        or host.endswith(".local")
    ):
        return False
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return False
    labels = host.split(".")
    return all(_HOST_LABEL(label) is not None for label in labels)


def _split_https_uri(
    value: object,
    *,
    allow_query: bool,
) -> tuple[SplitResult, str]:
    if type(value) is not str or not value or _has_control(value) or "\\" in value:
        raise _invalid_metadata()
    try:
        if not 1 <= len(value.encode("utf-8")) <= _MAX_URI_BYTES:
            raise _invalid_metadata()
        parsed = urlsplit(value)
        port = parsed.port
    except (UnicodeError, ValueError):
        raise _invalid_metadata() from None
    hostname = parsed.hostname
    if (
        parsed.scheme.casefold() != "https"
        or not parsed.netloc
        or hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or (parsed.query and not allow_query)
        or not hostname.isascii()
    ):
        raise _invalid_metadata()
    host = hostname.lower()
    if not _valid_registered_name(host):
        raise _invalid_metadata()
    effective_port = 443 if port is None else port
    if not 1 <= effective_port <= 65535:
        raise _invalid_metadata()
    origin = f"https://{host}"
    if effective_port != 443:
        origin += f":{effective_port}"
    return parsed, origin


def _canonical_origin(value: object) -> str:
    parsed, origin = _split_https_uri(value, allow_query=False)
    if parsed.path not in {"", "/"} or parsed.path == "/" or value != origin:
        raise _invalid_metadata()
    return origin


@dataclass(frozen=True, slots=True, repr=False)
class OidcEndpointOriginPolicy:
    allowed_origins: frozenset[str]

    def __post_init__(self) -> None:
        if (
            type(self.allowed_origins) is not frozenset
            or not 1 <= len(self.allowed_origins) <= 4
        ):
            raise _invalid_metadata()
        for origin in self.allowed_origins:
            if type(origin) is not str or _canonical_origin(origin) != origin:
                raise _invalid_metadata()

    def __repr__(self) -> str:
        return "<OidcEndpointOriginPolicy redacted>"

    def _validate_uri(self, value: object, *, allow_query: bool) -> str:
        _parsed, origin = _split_https_uri(value, allow_query=allow_query)
        if origin not in self.allowed_origins:
            raise _invalid_metadata()
        assert type(value) is str
        return value


@dataclass(frozen=True, slots=True, repr=False)
class ValidatedOidcDiscoveryMetadata:
    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str

    def __post_init__(self) -> None:
        _split_https_uri(self.issuer, allow_query=False)
        _split_https_uri(self.authorization_endpoint, allow_query=True)
        _split_https_uri(self.token_endpoint, allow_query=False)
        _split_https_uri(self.jwks_uri, allow_query=False)

    def __repr__(self) -> str:
        return "<ValidatedOidcDiscoveryMetadata redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class ValidatedOidcJwk:
    kid: str
    modulus: int
    exponent: int

    def __post_init__(self) -> None:
        if (
            not _valid_kid(self.kid)
            or type(self.modulus) is not int
            or not 2048 <= self.modulus.bit_length() <= 8192
            or self.modulus % 2 != 1
            or type(self.exponent) is not int
            or not 3 <= self.exponent <= 4294967295
            or self.exponent % 2 != 1
        ):
            raise _invalid_metadata()

    def __repr__(self) -> str:
        return "<ValidatedOidcJwk redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class ValidatedOidcJwks:
    issuer: str
    jwks_uri: str
    keys: tuple[ValidatedOidcJwk, ...]

    def __post_init__(self) -> None:
        _split_https_uri(self.issuer, allow_query=False)
        _split_https_uri(self.jwks_uri, allow_query=False)
        if (
            type(self.keys) is not tuple
            or not 1 <= len(self.keys) <= 16
            or any(type(key) is not ValidatedOidcJwk for key in self.keys)
            or len({key.kid for key in self.keys}) != len(self.keys)
        ):
            raise _invalid_metadata()
        object.__setattr__(self, "keys", tuple(self.keys))

    def __repr__(self) -> str:
        return "<ValidatedOidcJwks redacted>"


def _build_discovery_url(issuer: str) -> str:
    if type(issuer) is not str:
        raise _invalid_metadata()
    prefix = issuer[:-1] if issuer.endswith("/") else issuer
    result = prefix + "/.well-known/openid-configuration"
    if len(result.encode("utf-8")) > _MAX_URI_BYTES:
        raise _invalid_metadata()
    return result


def _string_array(
    value: object,
    *,
    required: bool,
) -> list[str]:
    if (
        type(value) is not list
        or (required and not value)
        or len(value) > 32
        or any(type(item) is not str for item in value)
        or len(set(value)) != len(value)
    ):
        raise _invalid_metadata()
    return value


def _valid_json_content_type(value: str | None) -> bool:
    if type(value) is not str:
        return False
    parts = [part.strip() for part in value.split(";")]
    return parts[0].casefold() == "application/json" and (
        len(parts) == 1 or (len(parts) == 2 and parts[1].casefold() == "charset=utf-8")
    )


def _validate_discovery_document(
    payload: bytes,
    *,
    configured_issuer: str,
    origin_policy: OidcEndpointOriginPolicy,
) -> ValidatedOidcDiscoveryMetadata:
    value = _parse_oidc_json_object(payload)
    required_names = (
        "issuer",
        "authorization_endpoint",
        "token_endpoint",
        "jwks_uri",
        "response_types_supported",
        "subject_types_supported",
        "id_token_signing_alg_values_supported",
    )
    if any(name not in value for name in required_names):
        raise _invalid_metadata()
    issuer = value["issuer"]
    if type(issuer) is not str or issuer != configured_issuer:
        raise _invalid_metadata()
    response_types = _string_array(value["response_types_supported"], required=True)
    subject_types = _string_array(value["subject_types_supported"], required=True)
    signing_algorithms = _string_array(
        value["id_token_signing_alg_values_supported"], required=True
    )
    if (
        "code" not in response_types
        or any(item not in {"public", "pairwise"} for item in subject_types)
        or "RS256" not in signing_algorithms
    ):
        raise _invalid_metadata()
    optional_requirements = (
        ("token_endpoint_auth_methods_supported", "client_secret_basic"),
        ("scopes_supported", "openid"),
        ("code_challenge_methods_supported", "S256"),
    )
    for name, required_item in optional_requirements:
        if name in value and required_item not in _string_array(
            value[name], required=True
        ):
            raise _invalid_metadata()
    if "claims_supported" in value:
        _string_array(value["claims_supported"], required=False)
    authorization = origin_policy._validate_uri(
        value["authorization_endpoint"], allow_query=True
    )
    token = origin_policy._validate_uri(value["token_endpoint"], allow_query=False)
    jwks = origin_policy._validate_uri(value["jwks_uri"], allow_query=False)
    origin_policy._validate_uri(issuer, allow_query=False)
    return ValidatedOidcDiscoveryMetadata(issuer, authorization, token, jwks)


def _valid_kid(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 128
        and value.isascii()
        and all(character in _KID_CHARACTERS for character in value)
    )


def _base64url_uint(value: object) -> int:
    if (
        type(value) is not str
        or not value
        or not value.isascii()
        or any(character not in _BASE64URL for character in value)
    ):
        raise _invalid_metadata()
    try:
        decoded = base64.b64decode(
            (value + "=" * (-len(value) % 4)).encode("ascii"),
            altchars=b"-_",
            validate=True,
        )
    except (UnicodeError, ValueError):
        raise _invalid_metadata() from None
    if not decoded or decoded[0] == 0:
        raise _invalid_metadata()
    canonical = base64.urlsafe_b64encode(decoded).rstrip(b"=").decode("ascii")
    if canonical != value:
        raise _invalid_metadata()
    result = int.from_bytes(decoded, "big")
    if result <= 0:
        raise _invalid_metadata()
    return result


def _validate_bounded_jwk_metadata(jwk: dict[str, object]) -> None:
    if len(jwk) > 32 or _PRIVATE_RSA_MEMBERS.intersection(jwk):
        raise _invalid_metadata()
    if _URL_BEARING_MEMBERS.intersection(jwk):
        raise _invalid_metadata()
    kid = jwk.get("kid")
    if kid is not None and not _valid_kid(kid):
        raise _invalid_metadata()
    if "x5c" in jwk:
        x5c = jwk["x5c"]
        if (
            type(x5c) is not list
            or len(x5c) > 4
            or any(
                type(item) is not str
                or not item.isascii()
                or len(item) > 16384
                or _has_control(item)
                for item in x5c
            )
        ):
            raise _invalid_metadata()
    for name in ("x5t", "x5t#S256"):
        if name in jwk:
            value = jwk[name]
            if (
                type(value) is not str
                or not value.isascii()
                or not 1 <= len(value) <= 1024
                or _has_control(value)
            ):
                raise _invalid_metadata()


def _validate_jwks_document(
    payload: bytes,
    *,
    issuer: str,
    jwks_uri: str,
) -> ValidatedOidcJwks:
    value = _parse_oidc_json_object(payload)
    raw_keys = value.get("keys")
    if type(raw_keys) is not list or not 1 <= len(raw_keys) <= 16:
        raise _invalid_metadata()
    seen_kids: set[str] = set()
    validated: list[ValidatedOidcJwk] = []
    for raw_key in raw_keys:
        if type(raw_key) is not dict:
            raise _invalid_metadata()
        _validate_bounded_jwk_metadata(raw_key)
        kid = raw_key.get("kid")
        if type(kid) is str:
            if kid in seen_kids:
                raise _invalid_metadata()
            seen_kids.add(kid)
        kty = raw_key.get("kty")
        if type(kty) is not str or not 1 <= len(kty) <= 16 or not kty.isascii():
            raise _invalid_metadata()
        if kty != "RSA":
            continue
        if (
            (kid is not None and not _valid_kid(kid))
            or raw_key.get("use", "sig") != "sig"
            or raw_key.get("alg", "RS256") != "RS256"
            or (
                "key_ops" in raw_key
                and (
                    type(raw_key["key_ops"]) is not list
                    or raw_key["key_ops"] != ["verify"]
                )
            )
        ):
            raise _invalid_metadata()
        modulus = _base64url_uint(raw_key.get("n"))
        exponent = _base64url_uint(raw_key.get("e"))
        if kid is None:
            if (
                not 2048 <= modulus.bit_length() <= 8192
                or modulus % 2 != 1
                or not 3 <= exponent <= 4294967295
                or exponent % 2 != 1
            ):
                raise _invalid_metadata()
            continue
        assert type(kid) is str
        validated.append(ValidatedOidcJwk(kid, modulus, exponent))
    if not validated:
        raise _invalid_metadata()
    return ValidatedOidcJwks(issuer, jwks_uri, tuple(validated))


def _strict_http_date(value: str | None) -> datetime | None:
    if value is None:
        return None
    if type(value) is not str:
        raise _invalid_metadata()
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            raise ValueError
        normalized = parsed.astimezone(UTC)
        if format_datetime(normalized, usegmt=True) != value:
            raise ValueError
        return normalized
    except (TypeError, ValueError, OverflowError):
        raise _invalid_metadata() from None


def _valid_etag(value: str | None) -> bool:
    if value is None:
        return True
    if type(value) is not str:
        return False
    try:
        if len(value.encode("ascii", "strict")) > 1024:
            return False
    except UnicodeError:
        return False
    candidate = value[2:] if value.startswith("W/") else value
    return (
        len(candidate) >= 2
        and candidate[0] == candidate[-1] == '"'
        and all(
            ord(character) == 0x21 or 0x23 <= ord(character) <= 0x7E
            for character in candidate[1:-1]
        )
    )


@dataclass(frozen=True, slots=True)
class _CacheDirectives:
    max_age: int | None
    no_store: bool
    no_cache: bool
    must_revalidate: bool


def _cache_directives(values: tuple[str, ...]) -> _CacheDirectives:
    selected: dict[str, str | None] = {}
    for field in values:
        if type(field) is not str or not field.isascii() or _has_control(field):
            raise _invalid_metadata()
        for raw_directive in field.split(","):
            directive = raw_directive.strip()
            if not directive:
                raise _invalid_metadata()
            name, separator, raw_value = directive.partition("=")
            name = name.strip().casefold()
            if name not in {"max-age", "no-store", "no-cache", "must-revalidate"}:
                continue
            if name in selected:
                raise _invalid_metadata()
            selected[name] = raw_value.strip() if separator else None
    for flag in ("no-store", "no-cache", "must-revalidate"):
        if flag in selected and selected[flag] is not None:
            raise _invalid_metadata()
    maximum = selected.get("max-age")
    max_age: int | None = None
    if "max-age" in selected:
        if maximum is None:
            raise _invalid_metadata()
        token = maximum
        if len(token) >= 2 and token[0] == token[-1] == '"':
            token = token[1:-1]
        if not token or not token.isascii() or not token.isdecimal():
            raise _invalid_metadata()
        max_age = int(token, 10)
        if not 0 <= max_age <= _MAX_AGE:
            raise _invalid_metadata()
    return _CacheDirectives(
        max_age,
        "no-store" in selected,
        "no-cache" in selected,
        "must-revalidate" in selected,
    )


@dataclass(frozen=True, slots=True)
class _CachePolicy:
    deadline: float
    no_store: bool
    malformed: bool


def _cache_policy(
    headers: OidcHttpResponseHeaders,
    *,
    request_wall: datetime,
    request_monotonic: float,
    response_wall: datetime,
    response_monotonic: float,
) -> _CachePolicy:
    del request_wall
    no_store_hint = any(
        directive.strip().casefold() == "no-store"
        for field in headers.cache_control
        for directive in field.split(",")
    )
    try:
        directives = _cache_directives(headers.cache_control)
        age = 0
        if headers.age is not None:
            if not headers.age.isascii() or not headers.age.isdecimal():
                raise _invalid_metadata()
            age = int(headers.age, 10)
            if not 0 <= age <= _MAX_AGE:
                raise _invalid_metadata()
        date = _strict_http_date(headers.date)
        expires = _strict_http_date(headers.expires)
        _strict_http_date(headers.last_modified)
        if not _valid_etag(headers.etag):
            raise _invalid_metadata()
        if response_monotonic < request_monotonic:
            raise _invalid_metadata()
        response_delay = response_monotonic - request_monotonic
        apparent_age = (
            max(0.0, (response_wall - date).total_seconds())
            if date is not None
            else 0.0
        )
        corrected_age = max(apparent_age, age + response_delay)
        if directives.max_age is not None:
            lifetime = float(directives.max_age)
        elif expires is not None:
            effective_date = date if date is not None else response_wall
            lifetime = max(0.0, (expires - effective_date).total_seconds())
        else:
            lifetime = float(_FALLBACK_CACHE_SECONDS)
        remaining = min(max(0.0, lifetime - corrected_age), _MAX_CACHE_SECONDS)
        if directives.no_cache:
            remaining = 0.0
        deadline = response_monotonic + remaining
        if not math.isfinite(deadline):
            raise _invalid_metadata()
        return _CachePolicy(deadline, directives.no_store, False)
    except (ArithmeticError, UnicodeError, ValueError):
        return _CachePolicy(response_monotonic, no_store_hint, True)


@dataclass(frozen=True, slots=True)
class _DiscoveryCacheEntry:
    value: ValidatedOidcDiscoveryMetadata
    source_uri: str
    deadline: float
    etag: str | None
    last_modified: str | None
    headers: OidcHttpResponseHeaders


@dataclass(frozen=True, slots=True)
class _JwksCacheEntry:
    value: ValidatedOidcJwks
    source_uri: str
    deadline: float
    etag: str | None
    last_modified: str | None
    headers: OidcHttpResponseHeaders


class _MetadataOutcome(Enum):
    AVAILABLE = "available"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    CONFIGURATION_UNAVAILABLE = "configuration_unavailable"


@dataclass(frozen=True, slots=True)
class _DiscoveryResult:
    outcome: _MetadataOutcome
    value: ValidatedOidcDiscoveryMetadata | None


@dataclass(frozen=True, slots=True)
class _JwksResult:
    outcome: _MetadataOutcome
    value: ValidatedOidcJwks | None


def _merge_304_headers(
    prior: OidcHttpResponseHeaders,
    current: OidcHttpResponseHeaders,
) -> OidcHttpResponseHeaders:
    return OidcHttpResponseHeaders(
        prior.content_type,
        current.cache_control if current.cache_control else prior.cache_control,
        current.age if current.age is not None else prior.age,
        current.date if current.date is not None else prior.date,
        current.expires if current.expires is not None else prior.expires,
        current.etag if current.etag is not None else prior.etag,
        current.last_modified
        if current.last_modified is not None
        else prior.last_modified,
    )


class _OidcMetadataCache:
    __slots__ = (
        "_closed",
        "_discovery_entry",
        "_discovery_flight",
        "_http",
        "_issuer",
        "_jwks_entry",
        "_jwks_flight",
        "_jwks_forced_flight",
        "_last_monotonic",
        "_monotonic_clock",
        "_origin_policy",
        "_wall_clock",
    )

    def __init__(
        self,
        *,
        issuer: str,
        origin_policy: OidcEndpointOriginPolicy,
        http_client: OidcHttpClient,
        wall_clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
    ) -> None:
        self._issuer = issuer
        self._origin_policy = origin_policy
        self._http = http_client
        self._wall_clock = wall_clock
        self._monotonic_clock = monotonic_clock
        self._last_monotonic: float | None = None
        self._discovery_entry: _DiscoveryCacheEntry | None = None
        self._jwks_entry: _JwksCacheEntry | None = None
        self._discovery_flight: asyncio.Task[_DiscoveryResult] | None = None
        self._jwks_flight: asyncio.Task[_JwksResult] | None = None
        self._jwks_forced_flight: asyncio.Task[_JwksResult] | None = None
        self._closed = False

    def _wall(self) -> datetime:
        value = self._wall_clock()
        if (
            type(value) is not datetime
            or value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise _invalid_metadata()
        try:
            return value.astimezone(UTC)
        except (OverflowError, ValueError):
            raise _invalid_metadata() from None

    def _monotonic(self) -> float:
        value = self._monotonic_clock()
        if type(value) not in (int, float) or type(value) is bool:
            raise _invalid_metadata()
        result = float(value)
        if (
            not math.isfinite(result)
            or result < 0
            or (self._last_monotonic is not None and result < self._last_monotonic)
        ):
            raise _invalid_metadata()
        self._last_monotonic = result
        return result

    async def _wait_discovery(
        self, task: asyncio.Task[_DiscoveryResult]
    ) -> _DiscoveryResult:
        try:
            return await asyncio.wait_for(
                asyncio.shield(task), timeout=_OPERATION_TIMEOUT_SECONDS
            )
        except TimeoutError:
            return _DiscoveryResult(_MetadataOutcome.PROVIDER_UNAVAILABLE, None)

    async def _wait_jwks(self, task: asyncio.Task[_JwksResult]) -> _JwksResult:
        try:
            return await asyncio.wait_for(
                asyncio.shield(task), timeout=_OPERATION_TIMEOUT_SECONDS
            )
        except TimeoutError:
            return _JwksResult(_MetadataOutcome.PROVIDER_UNAVAILABLE, None)

    async def discovery(self) -> _DiscoveryResult:
        if self._closed:
            return _DiscoveryResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        try:
            now = self._monotonic()
        except ValueError:
            return _DiscoveryResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        entry = self._discovery_entry
        if entry is not None and now < entry.deadline:
            return _DiscoveryResult(_MetadataOutcome.AVAILABLE, entry.value)
        task = self._discovery_flight
        if task is None:
            task = asyncio.create_task(self._run_discovery_refresh(entry))
            self._discovery_flight = task
        return await self._wait_discovery(task)

    async def _run_discovery_refresh(
        self, prior: _DiscoveryCacheEntry | None
    ) -> _DiscoveryResult:
        try:
            return await self._fetch_discovery(prior)
        finally:
            if self._discovery_flight is asyncio.current_task():
                self._discovery_flight = None

    async def jwks(
        self,
        metadata: ValidatedOidcDiscoveryMetadata,
        *,
        force: bool,
        observed: ValidatedOidcJwks | None = None,
    ) -> _JwksResult:
        if self._closed:
            return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        if type(metadata) is not ValidatedOidcDiscoveryMetadata:
            return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        prior = self._jwks_entry
        if prior is not None and prior.source_uri != metadata.jwks_uri:
            prior = None
        if not force:
            try:
                now = self._monotonic()
            except ValueError:
                return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
            if prior is not None and now < prior.deadline:
                return _JwksResult(_MetadataOutcome.AVAILABLE, prior.value)
            task = self._jwks_flight
            if task is None:
                task = asyncio.create_task(
                    self._run_jwks_refresh(metadata, prior, forced=False)
                )
                self._jwks_flight = task
            return await self._wait_jwks(task)
        if prior is not None and observed is not None and prior.value is not observed:
            return _JwksResult(_MetadataOutcome.AVAILABLE, prior.value)
        task = self._jwks_forced_flight
        if task is None:
            task = asyncio.create_task(
                self._run_jwks_refresh(metadata, None, forced=True)
            )
            self._jwks_forced_flight = task
        return await self._wait_jwks(task)

    async def _run_jwks_refresh(
        self,
        metadata: ValidatedOidcDiscoveryMetadata,
        prior: _JwksCacheEntry | None,
        *,
        forced: bool,
    ) -> _JwksResult:
        try:
            return await self._fetch_jwks(metadata, prior)
        finally:
            current = asyncio.current_task()
            if forced and self._jwks_forced_flight is current:
                self._jwks_forced_flight = None
            if not forced and self._jwks_flight is current:
                self._jwks_flight = None

    def _request(
        self,
        *,
        url: str,
        resource: OidcHttpResource,
        etag: str | None,
        last_modified: str | None,
    ) -> OidcHttpRequest:
        headers: list[tuple[str, str]] = [
            ("Accept", "application/json"),
            ("Accept-Encoding", "identity"),
            ("User-Agent", _USER_AGENT),
        ]
        if etag is not None:
            headers.append(("If-None-Match", etag))
        elif last_modified is not None:
            headers.append(("If-Modified-Since", last_modified))
        return OidcHttpRequest("GET", url, resource, tuple(headers), None)

    async def _timed_response(
        self, request: OidcHttpRequest
    ) -> tuple[
        OidcHttpResponse | None,
        _MetadataOutcome | None,
        datetime | None,
        float | None,
        datetime | None,
        float | None,
    ]:
        try:
            request_wall = self._wall()
            request_monotonic = self._monotonic()
        except ValueError:
            return (
                None,
                _MetadataOutcome.CONFIGURATION_UNAVAILABLE,
                None,
                None,
                None,
                None,
            )
        result = await self._http.send(request)
        if result.outcome is OidcHttpOutcome.PROVIDER_UNAVAILABLE:
            return None, _MetadataOutcome.PROVIDER_UNAVAILABLE, None, None, None, None
        if result.outcome is OidcHttpOutcome.POLICY_REJECTED:
            return (
                None,
                _MetadataOutcome.CONFIGURATION_UNAVAILABLE,
                None,
                None,
                None,
                None,
            )
        assert result.response is not None
        try:
            response_wall = self._wall()
            response_monotonic = self._monotonic()
        except ValueError:
            return (
                None,
                _MetadataOutcome.CONFIGURATION_UNAVAILABLE,
                None,
                None,
                None,
                None,
            )
        return (
            result.response,
            None,
            request_wall,
            request_monotonic,
            response_wall,
            response_monotonic,
        )

    async def _fetch_discovery(
        self, prior: _DiscoveryCacheEntry | None
    ) -> _DiscoveryResult:
        try:
            url = _build_discovery_url(self._issuer)
            self._origin_policy._validate_uri(url, allow_query=False)
            request = self._request(
                url=url,
                resource=OidcHttpResource.DISCOVERY,
                etag=prior.etag if prior is not None else None,
                last_modified=prior.last_modified if prior is not None else None,
            )
        except ValueError:
            return _DiscoveryResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        (
            response,
            failure,
            req_wall,
            req_mono,
            res_wall,
            res_mono,
        ) = await self._timed_response(request)
        if failure is not None:
            return _DiscoveryResult(failure, None)
        assert response is not None
        assert req_wall is not None and req_mono is not None
        assert res_wall is not None and res_mono is not None
        if response.status_code in {408, 429} or response.status_code >= 500:
            return _DiscoveryResult(_MetadataOutcome.PROVIDER_UNAVAILABLE, None)
        if response.status_code == 304:
            if prior is None or prior.source_uri != url or response.body:
                return _DiscoveryResult(
                    _MetadataOutcome.CONFIGURATION_UNAVAILABLE, None
                )
            merged = _merge_304_headers(prior.headers, response.headers)
            policy = _cache_policy(
                merged,
                request_wall=req_wall,
                request_monotonic=req_mono,
                response_wall=res_wall,
                response_monotonic=res_mono,
            )
            if policy.malformed:
                return _DiscoveryResult(
                    _MetadataOutcome.CONFIGURATION_UNAVAILABLE, None
                )
            if policy.no_store:
                self._discovery_entry = None
            else:
                self._discovery_entry = _DiscoveryCacheEntry(
                    prior.value,
                    url,
                    policy.deadline,
                    merged.etag,
                    merged.last_modified,
                    merged,
                )
            return _DiscoveryResult(_MetadataOutcome.AVAILABLE, prior.value)
        if response.status_code != 200 or not _valid_json_content_type(
            response.headers.content_type
        ):
            return _DiscoveryResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        try:
            value = _validate_discovery_document(
                response.body,
                configured_issuer=self._issuer,
                origin_policy=self._origin_policy,
            )
        except ValueError:
            return _DiscoveryResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        policy = _cache_policy(
            response.headers,
            request_wall=req_wall,
            request_monotonic=req_mono,
            response_wall=res_wall,
            response_monotonic=res_mono,
        )
        if policy.no_store:
            self._discovery_entry = None
        else:
            self._discovery_entry = _DiscoveryCacheEntry(
                value,
                url,
                policy.deadline,
                response.headers.etag if _valid_etag(response.headers.etag) else None,
                response.headers.last_modified
                if _strict_date_or_none(response.headers.last_modified)
                else None,
                response.headers,
            )
        return _DiscoveryResult(_MetadataOutcome.AVAILABLE, value)

    async def _fetch_jwks(
        self,
        metadata: ValidatedOidcDiscoveryMetadata,
        prior: _JwksCacheEntry | None,
    ) -> _JwksResult:
        url = metadata.jwks_uri
        try:
            self._origin_policy._validate_uri(url, allow_query=False)
            request = self._request(
                url=url,
                resource=OidcHttpResource.JWKS,
                etag=prior.etag if prior is not None else None,
                last_modified=prior.last_modified if prior is not None else None,
            )
        except ValueError:
            return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        (
            response,
            failure,
            req_wall,
            req_mono,
            res_wall,
            res_mono,
        ) = await self._timed_response(request)
        if failure is not None:
            return _JwksResult(failure, None)
        assert response is not None
        assert req_wall is not None and req_mono is not None
        assert res_wall is not None and res_mono is not None
        if response.status_code in {408, 429} or response.status_code >= 500:
            return _JwksResult(_MetadataOutcome.PROVIDER_UNAVAILABLE, None)
        if response.status_code == 304:
            if prior is None or prior.source_uri != url or response.body:
                return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
            merged = _merge_304_headers(prior.headers, response.headers)
            policy = _cache_policy(
                merged,
                request_wall=req_wall,
                request_monotonic=req_mono,
                response_wall=res_wall,
                response_monotonic=res_mono,
            )
            if policy.malformed:
                return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
            if policy.no_store:
                self._jwks_entry = None
            else:
                self._jwks_entry = _JwksCacheEntry(
                    prior.value,
                    url,
                    policy.deadline,
                    merged.etag,
                    merged.last_modified,
                    merged,
                )
            return _JwksResult(_MetadataOutcome.AVAILABLE, prior.value)
        if response.status_code != 200 or not _valid_json_content_type(
            response.headers.content_type
        ):
            return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        try:
            value = _validate_jwks_document(
                response.body,
                issuer=metadata.issuer,
                jwks_uri=url,
            )
        except ValueError:
            return _JwksResult(_MetadataOutcome.CONFIGURATION_UNAVAILABLE, None)
        policy = _cache_policy(
            response.headers,
            request_wall=req_wall,
            request_monotonic=req_mono,
            response_wall=res_wall,
            response_monotonic=res_mono,
        )
        if policy.no_store:
            self._jwks_entry = None
        else:
            self._jwks_entry = _JwksCacheEntry(
                value,
                url,
                policy.deadline,
                response.headers.etag if _valid_etag(response.headers.etag) else None,
                response.headers.last_modified
                if _strict_date_or_none(response.headers.last_modified)
                else None,
                response.headers,
            )
        return _JwksResult(_MetadataOutcome.AVAILABLE, value)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        tasks = tuple(
            task
            for task in (
                self._discovery_flight,
                self._jwks_flight,
                self._jwks_forced_flight,
            )
            if task is not None and not task.done()
        )
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._discovery_entry = None
        self._jwks_entry = None
        self._discovery_flight = None
        self._jwks_flight = None
        self._jwks_forced_flight = None
        await self._http.aclose()


def _strict_date_or_none(value: str | None) -> bool:
    if value is None:
        return False
    try:
        _strict_http_date(value)
    except ValueError:
        return False
    return True
