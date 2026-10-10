"""Provider-neutral same-origin session-bound mutation authorization guard."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.csrf import (
    CsrfHmacKeyring,
    _SessionBoundCsrfTokenCodec,
)
from game_market_intel.authentication.csrf import (
    _parse_wire_token as _parse_csrf_wire_token,
)
from game_market_intel.authentication.current_session import (
    CookieDisposition,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
    _CurrentSessionProofResolution,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    _CurrentApplicationSessionProof,
)

type SessionMutationOutcome = Literal[
    "not_applicable",
    "authorized",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

_REQUEST_ERROR = "Session mutation request metadata is invalid."
_RESULT_ERROR = "Session mutation authorization result is invalid."
_GUARD_ERROR = "Session mutation guard configuration is invalid."
_PRIVATE_MATERIAL_ERROR = "Session mutation authorization material is invalid."
_PRIVATE_GUARD_ERROR = "Session mutation guard private operation is invalid."
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_PROTECTED_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_HOST_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
_PERCENT_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")


@dataclass(frozen=True, slots=True, repr=False)
class _TrustedOrigin:
    scheme: Literal["https"]
    host: str = field(repr=False)
    port: int


@dataclass(frozen=True, slots=True, repr=False)
class SessionMutationRequestMetadata:
    method: str
    origin: str | None
    referer: str | None
    sec_fetch_site: str | None
    content_type: str | None
    csrf_token: str | None = field(repr=False)
    session_cookie: str | None = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        if not _request_field_types_are_exact(self):
            raise ValueError(_REQUEST_ERROR)

    def __repr__(self) -> str:
        return "SessionMutationRequestMetadata()"


@dataclass(frozen=True, slots=True)
class SessionMutationAuthorizationResult:
    outcome: SessionMutationOutcome
    cookie_disposition: CookieDisposition
    context: SafeAuthenticatedSessionContext | None = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.outcome) is not str or type(self.cookie_disposition) is not str:
            raise ValueError(_RESULT_ERROR)
        expected: dict[SessionMutationOutcome, tuple[CookieDisposition, bool]] = {
            "not_applicable": ("no_cookie_action", False),
            "authorized": ("retain_cookie", True),
            "rejected": ("no_cookie_action", False),
            "anonymous": ("no_cookie_action", False),
            "invalid_session": ("clear_cookie", False),
            "account_unavailable": ("clear_cookie", False),
            "deletion_pending": ("clear_cookie", False),
            "service_unavailable": ("retain_cookie", False),
        }
        lawful = expected.get(self.outcome)
        if self.outcome == "rejected" and self.cookie_disposition == "retain_cookie":
            lawful = ("retain_cookie", False)
        if lawful is None or self.cookie_disposition != lawful[0]:
            raise ValueError(_RESULT_ERROR)
        if lawful[1]:
            if type(self.context) is not SafeAuthenticatedSessionContext:
                raise ValueError(_RESULT_ERROR)
        elif self.context is not None:
            raise ValueError(_RESULT_ERROR)


@dataclass(frozen=True, slots=True, repr=False)
class _SessionMutationAuthorizationMaterial:
    authorization: SessionMutationAuthorizationResult
    current_session_digest: bytes | None = field(repr=False)
    observed_at: datetime | None = field(repr=False)

    def __post_init__(self) -> None:
        try:
            if type(self.authorization) is not SessionMutationAuthorizationResult:
                raise ValueError(_PRIVATE_MATERIAL_ERROR)
            if self.authorization.outcome == "authorized":
                if (
                    self.authorization.cookie_disposition != "retain_cookie"
                    or type(self.authorization.context)
                    is not SafeAuthenticatedSessionContext
                    or type(self.current_session_digest) is not bytes
                    or len(self.current_session_digest) != 32
                    or type(self.observed_at) is not datetime
                    or self.observed_at.tzinfo is None
                    or self.observed_at.utcoffset() is None
                ):
                    raise ValueError(_PRIVATE_MATERIAL_ERROR)
                digest = memoryview(self.current_session_digest).tobytes()
                observed_at = self.observed_at.astimezone(UTC)
                object.__setattr__(self, "current_session_digest", digest)
                object.__setattr__(self, "observed_at", observed_at)
            elif (
                self.current_session_digest is not None or self.observed_at is not None
            ):
                raise ValueError(_PRIVATE_MATERIAL_ERROR)
        except Exception:
            raise ValueError(_PRIVATE_MATERIAL_ERROR) from None

    def __repr__(self) -> str:
        return "_SessionMutationAuthorizationMaterial()"


def _request_field_types_are_exact(request: SessionMutationRequestMetadata) -> bool:
    return (
        type(request.method) is str
        and (request.origin is None or type(request.origin) is str)
        and (request.referer is None or type(request.referer) is str)
        and (request.sec_fetch_site is None or type(request.sec_fetch_site) is str)
        and (request.content_type is None or type(request.content_type) is str)
        and (request.csrf_token is None or type(request.csrf_token) is str)
        and (request.session_cookie is None or type(request.session_cookie) is str)
        and type(request.correlation_id) is UUID
    )


def _bounded_ascii(value: str, minimum: int, maximum: int) -> bool:
    return minimum <= len(value) <= maximum and value.isascii()


def _clean_ascii(value: str) -> bool:
    return value.isascii() and all(
        0x21 <= ord(character) <= 0x7E for character in value
    )


def _valid_dns_host(host: str, *, canonical_case: bool) -> str | None:
    if (
        not host
        or len(host) > 253
        or not host.isascii()
        or host.endswith(".")
        or "[" in host
        or "]" in host
    ):
        return None
    normalized = host.lower()
    if canonical_case and host != normalized:
        return None
    labels = normalized.split(".")
    if (
        len(labels) < 2
        or normalized == "localhost"
        or all(label.isdigit() for label in labels)
        or any(_HOST_LABEL.fullmatch(label) is None for label in labels)
    ):
        return None
    return normalized


def _split_authority(authority: str, *, canonical_case: bool) -> tuple[str, int] | None:
    if not authority or "@" in authority or "%" in authority or "," in authority:
        return None
    if authority.count(":") > 1:
        return None
    if ":" in authority:
        host, port_text = authority.rsplit(":", 1)
        if (
            not port_text
            or not port_text.isascii()
            or not port_text.isdecimal()
            or (len(port_text) > 1 and port_text.startswith("0"))
        ):
            return None
        port = int(port_text)
        if not 1 <= port <= 65535:
            return None
    else:
        host = authority
        port = 443
    normalized_host = _valid_dns_host(host, canonical_case=canonical_case)
    if normalized_host is None:
        return None
    return normalized_host, port


def _valid_percent_escapes(value: str) -> bool:
    index = 0
    while True:
        index = value.find("%", index)
        if index < 0:
            return True
        match = _PERCENT_ESCAPE.match(value, index)
        if match is None:
            return False
        index = match.end()


def _parse_https_value(
    value: str,
    *,
    maximum: int,
    canonical_case: bool,
    allow_resource: bool,
) -> _TrustedOrigin | None:
    if (
        not _bounded_ascii(value, 1, maximum)
        or not _clean_ascii(value)
        or "\\" in value
        or "://" not in value
    ):
        return None
    scheme, remainder = value.split("://", 1)
    if scheme != "https" if canonical_case else scheme.lower() != "https":
        return None
    separator_indexes = [
        index for marker in ("/", "?", "#") if (index := remainder.find(marker)) >= 0
    ]
    boundary = min(separator_indexes, default=len(remainder))
    authority = remainder[:boundary]
    resource = remainder[boundary:]
    if not allow_resource:
        if resource or "%" in value:
            return None
    else:
        if "#" in resource or not _valid_percent_escapes(resource):
            return None
    parsed_authority = _split_authority(authority, canonical_case=canonical_case)
    if parsed_authority is None:
        return None
    host, port = parsed_authority
    return _TrustedOrigin("https", host, port)


def _trusted_origin(value: str) -> _TrustedOrigin | None:
    return _parse_https_value(
        value,
        maximum=2048,
        canonical_case=True,
        allow_resource=False,
    )


def _observed_origin(value: str) -> _TrustedOrigin | None:
    return _parse_https_value(
        value,
        maximum=2048,
        canonical_case=False,
        allow_resource=False,
    )


def _referer_origin(value: str) -> _TrustedOrigin | None:
    return _parse_https_value(
        value,
        maximum=4096,
        canonical_case=False,
        allow_resource=True,
    )


def _preflight_passes(
    request: SessionMutationRequestMetadata,
    trusted_origin: _TrustedOrigin,
) -> bool:
    content_type = request.content_type
    if (
        not all(
            (
                request.origin is None or _bounded_ascii(request.origin, 1, 2048),
                request.referer is None or _bounded_ascii(request.referer, 1, 4096),
                request.sec_fetch_site is not None
                and _bounded_ascii(request.sec_fetch_site, 1, 16),
                content_type is not None and _bounded_ascii(content_type, 1, 256),
                request.csrf_token is not None
                and _bounded_ascii(request.csrf_token, 48, 63),
                request.session_cookie is None
                or _bounded_ascii(request.session_cookie, 0, 4096),
            )
        )
        or content_type is None
    ):
        return False
    observed = (
        _observed_origin(request.origin)
        if request.origin is not None
        else None
        if request.referer is None
        else _referer_origin(request.referer)
    )
    if observed != trusted_origin:
        return False
    if request.sec_fetch_site != "same-origin":
        return False
    return content_type.lower() == "application/json"


def http_origin_matches(
    expected_origin: str,
    *,
    origin: str | None,
    referer: str | None,
    sec_fetch_site: str | None,
) -> bool:
    """Check HTTP origin metadata only; this never authorizes a session."""
    try:
        if (
            type(expected_origin) is not str
            or (origin is not None and type(origin) is not str)
            or (referer is not None and type(referer) is not str)
            or type(sec_fetch_site) is not str
            or sec_fetch_site != "same-origin"
            or (origin is not None and not _bounded_ascii(origin, 1, 2048))
            or (referer is not None and not _bounded_ascii(referer, 1, 4096))
        ):
            return False
        trusted = _trusted_origin(expected_origin)
        observed = (
            _observed_origin(origin)
            if origin is not None
            else None
            if referer is None
            else _referer_origin(referer)
        )
        return trusted is not None and observed == trusted
    except Exception:
        return False


def _service_unavailable() -> SessionMutationAuthorizationResult:
    return SessionMutationAuthorizationResult(
        "service_unavailable",
        "retain_cookie",
        None,
    )


def _rejected(*, retain_cookie: bool = False) -> SessionMutationAuthorizationResult:
    return SessionMutationAuthorizationResult(
        "rejected",
        "retain_cookie" if retain_cookie else "no_cookie_action",
        None,
    )


def _validate_private_resolution(
    value: object,
) -> tuple[CurrentSessionResolution, _CurrentApplicationSessionProof | None] | None:
    if type(value) is not _CurrentSessionProofResolution:
        return None
    resolution = value.resolution
    proof = value.proof
    if type(resolution) is not CurrentSessionResolution:
        return None
    expected: dict[str, tuple[CookieDisposition, bool]] = {
        "anonymous": ("no_cookie_action", False),
        "authenticated": ("retain_cookie", True),
        "invalid_session": ("clear_cookie", False),
        "account_unavailable": ("clear_cookie", False),
        "deletion_pending": ("clear_cookie", False),
        "service_unavailable": ("retain_cookie", False),
    }
    lawful = expected.get(resolution.outcome)
    if lawful is None or resolution.cookie_disposition != lawful[0]:
        return None
    if lawful[1]:
        if (
            type(resolution.context) is not SafeAuthenticatedSessionContext
            or type(proof) is not _CurrentApplicationSessionProof
            or proof.context != resolution.context
        ):
            return None
    elif resolution.context is not None or proof is not None:
        return None
    return resolution, proof


class SessionMutationGuard:
    __slots__ = ("_clock", "_codec", "_current_session_service", "_trusted_origin")

    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        csrf_keyring: CsrfHmacKeyring,
        expected_origin: str,
        clock: Callable[[], datetime],
    ) -> None:
        if (
            type(current_session_service) is not CurrentSessionService
            or type(csrf_keyring) is not CsrfHmacKeyring
            or type(expected_origin) is not str
            or not callable(clock)
        ):
            raise ValueError(_GUARD_ERROR)
        trusted_origin = _trusted_origin(expected_origin)
        if trusted_origin is None:
            raise ValueError(_GUARD_ERROR)
        self._current_session_service = current_session_service
        self._codec = _SessionBoundCsrfTokenCodec(csrf_keyring)
        self._trusted_origin = trusted_origin
        self._clock = clock

    def __repr__(self) -> str:
        return "SessionMutationGuard()"

    def preflight_metadata(self, request: SessionMutationRequestMetadata) -> bool:
        """Reject unsafe metadata without resolving or authorizing any session."""
        try:
            return (
                type(request) is SessionMutationRequestMetadata
                and _request_field_types_are_exact(request)
                and request.method in _PROTECTED_METHODS
                and _preflight_passes(request, self._trusted_origin)
            )
        except Exception:
            return False

    def authorize(
        self,
        request: SessionMutationRequestMetadata,
        *,
        business_activity: bool = False,
    ) -> SessionMutationAuthorizationResult:
        return self._authorize_with_mutation_material(
            request, business_activity=business_activity
        ).authorization

    def _authorize_with_mutation_material(
        self,
        request: SessionMutationRequestMetadata,
        *,
        business_activity: bool = False,
    ) -> _SessionMutationAuthorizationMaterial:
        if type(business_activity) is not bool:
            raise ValueError(_REQUEST_ERROR)
        if type(request) is not SessionMutationRequestMetadata or not (
            _request_field_types_are_exact(request)
        ):
            raise ValueError(_REQUEST_ERROR)
        method = request.method
        if method in _SAFE_METHODS:
            return _SessionMutationAuthorizationMaterial(
                SessionMutationAuthorizationResult(
                    "not_applicable",
                    "no_cookie_action",
                    None,
                ),
                None,
                None,
            )
        if method not in _PROTECTED_METHODS:
            return _SessionMutationAuthorizationMaterial(_rejected(), None, None)
        try:
            if not _preflight_passes(request, self._trusted_origin):
                return _SessionMutationAuthorizationMaterial(_rejected(), None, None)
        except Exception:
            return _SessionMutationAuthorizationMaterial(_rejected(), None, None)
        try:
            proof_resolution = self._current_session_service._resolve_with_proof(
                request.session_cookie,
                correlation_id=request.correlation_id,
            )
            validated = _validate_private_resolution(proof_resolution)
        except Exception:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        if validated is None:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        resolution, proof = validated
        if resolution.outcome != "authenticated":
            return _SessionMutationAuthorizationMaterial(
                SessionMutationAuthorizationResult(
                    resolution.outcome,
                    resolution.cookie_disposition,
                    None,
                ),
                None,
                None,
            )
        if type(proof) is not _CurrentApplicationSessionProof:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        try:
            observed_at = self._clock()
            if (
                type(observed_at) is not datetime
                or observed_at.tzinfo is None
                or observed_at.utcoffset() is None
            ):
                return _SessionMutationAuthorizationMaterial(
                    _service_unavailable(), None, None
                )
            observed_at = observed_at.astimezone(UTC)
        except Exception:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        try:
            csrf_token = request.csrf_token
            if type(csrf_token) is not str:
                return _SessionMutationAuthorizationMaterial(_rejected(), None, None)
            verified = self._codec.verify(
                csrf_token,
                proof=proof,
                observed_at=observed_at,
            )
        except Exception:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        if type(verified) is not bool:
            return _SessionMutationAuthorizationMaterial(
                _service_unavailable(), None, None
            )
        if not verified:
            return _SessionMutationAuthorizationMaterial(
                _rejected(retain_cookie=True), None, None
            )
        if business_activity:
            from game_market_intel.authentication.business_session import (
                BusinessSessionAuthorization,
            )
            from game_market_intel.authentication.research_session_policy import (
                RESEARCH_POLICIES,
            )

            original = resolution.context
            assert original is not None
            if original.policy_version in RESEARCH_POLICIES:
                # Only after same-origin and CSRF verification. The input body
                # is already validated by the business route; no client flag.
                refreshed = self._current_session_service._resolve_with_proof(
                    request.session_cookie,
                    correlation_id=request.correlation_id,
                    business_activity=True,
                )
                current = refreshed.resolution.context
                if current is None:
                    if refreshed.resolution.outcome == "authenticated":
                        return _SessionMutationAuthorizationMaterial(
                            _service_unavailable(), None, None
                        )
                    return _SessionMutationAuthorizationMaterial(
                        SessionMutationAuthorizationResult(
                            refreshed.resolution.outcome,
                            refreshed.resolution.cookie_disposition,
                            None,
                        ),
                        None,
                        None,
                    )

                def binding(
                    value: SafeAuthenticatedSessionContext,
                ) -> BusinessSessionAuthorization:
                    assert value.credential_digest is not None
                    return BusinessSessionAuthorization(
                        value.user_id,
                        value.session_id,
                        value.credential_digest,
                        value.absolute_expires_at,
                        value.policy_version,
                    )

                if binding(original) != binding(current):
                    return _SessionMutationAuthorizationMaterial(
                        SessionMutationAuthorizationResult(
                            "invalid_session", "clear_cookie", None
                        ),
                        None,
                        None,
                    )
                resolution = refreshed.resolution
        return _SessionMutationAuthorizationMaterial(
            SessionMutationAuthorizationResult(
                "authorized",
                "retain_cookie",
                resolution.context,
            ),
            proof.session_digest,
            observed_at,
        )

    def _uses_session_token_codec(
        self,
        token_codec: ApplicationSessionTokenCodec,
    ) -> bool:
        return (
            type(token_codec) is ApplicationSessionTokenCodec
            and token_codec is self._current_session_service._token_codec
        )

    def _issue_replacement_csrf_token(
        self,
        proof: _CurrentApplicationSessionProof,
    ) -> str:
        try:
            if type(proof) is not _CurrentApplicationSessionProof:
                raise ValueError(_PRIVATE_GUARD_ERROR)
            token = self._codec.issue(proof)
            if type(token) is not str or _parse_csrf_wire_token(token) is None:
                raise ValueError(_PRIVATE_GUARD_ERROR)
            return token
        except Exception:
            raise ValueError(_PRIVATE_GUARD_ERROR) from None
