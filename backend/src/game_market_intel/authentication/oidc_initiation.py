"""Provider-neutral OIDC authorization-transaction initiation service."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Literal, cast
from urllib.parse import urlsplit
from uuid import UUID

from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
    _build_pkce_aad,
    _canonical_base64url_encode,
    _decode_transaction_cookie_wire,
    _derive_handle_digest,
    _derive_nonce_digest,
    _derive_pkce_challenge,
    _derive_state_digest,
    _encode_pkce_verifier,
    _encode_transaction_cookie,
    _OidcPkceSealingKeyRecord,
    _OidcTransactionHmacBundleRecord,
    _seal_pkce_verifier,
    _strict_canonical_base64url_decode,
)
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
    RevocationIntentGateway,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptCreateResult,
)

_DEPENDENCY_ERROR = "invalid OIDC initiation dependency"
_INPUT_ERROR = "invalid OIDC initiation input"
_RETURN_DESTINATION = re.compile(r"[a-z][a-z0-9_]{0,63}").fullmatch
_SCOPE = ("openid", "email")
_ORDINARY_INTENTS = frozenset({"sign_in", "sign_up"})


def _has_forbidden_text(value: str) -> bool:
    return value != value.strip() or any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


def _valid_bounded_text(value: object, *, maximum: int) -> bool:
    if type(value) is not str or _has_forbidden_text(value):
        return False
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError:
        return False
    return 1 <= size <= maximum


def _valid_https_uri(
    value: object,
    *,
    maximum: int | None,
    allow_query: bool,
) -> bool:
    if type(value) is not str or _has_forbidden_text(value):
        return False
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError:
        return False
    if size < 1 or (maximum is not None and size > maximum):
        return False
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        _ = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.netloc)
        and hostname is not None
        and parsed.username is None
        and parsed.password is None
        and parsed.fragment == ""
        and (allow_query or parsed.query == "")
    )


def _valid_destination(value: object) -> bool:
    return type(value) is str and _RETURN_DESTINATION(value) is not None


def _utc(value: object, *, message: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(message)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(message) from None


def _canonical_wire(value: object) -> bool:
    if type(value) is not str or len(value) != 43:
        return False
    try:
        _strict_canonical_base64url_decode(value, decoded_length=32)
    except ValueError:
        return False
    return True


@dataclass(frozen=True, slots=True, repr=False)
class OidcInitiationProviderConfiguration:
    provider_issuer: str = field(repr=False)
    client_identity: str = field(repr=False)
    redirect_uri: str = field(repr=False)
    scope: tuple[str, ...] = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not _valid_https_uri(
                self.provider_issuer,
                maximum=2048,
                allow_query=False,
            )
            or not _valid_bounded_text(self.client_identity, maximum=255)
            or not _valid_https_uri(
                self.redirect_uri,
                maximum=None,
                allow_query=True,
            )
            or type(self.scope) is not tuple
            or self.scope != _SCOPE
            or any(type(value) is not str for value in self.scope)
        ):
            raise ValueError(_DEPENDENCY_ERROR)

    def __repr__(self) -> str:
        return "<OidcInitiationProviderConfiguration redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcInitiationRequest:
    intent: str = field(repr=False)
    return_destination: str = field(repr=False)
    correlation_id: UUID = field(repr=False)
    revocation_intent: RevocationIntentCommand | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if (
            (
                self.revocation_intent is not None
                and (
                    type(self.revocation_intent) is not RevocationIntentCommand
                    or self.revocation_intent.action != "link"
                    or self.revocation_intent.authorization_attempt_id is not None
                    or self.intent != "sign_in"
                )
            )
            or type(self.intent) is not str
            or self.intent not in _ORDINARY_INTENTS
            or not _valid_destination(self.return_destination)
            or type(self.correlation_id) is not UUID
        ):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcInitiationRequest redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcAuthorizationRequestIntent:
    provider_issuer: str = field(repr=False)
    client_identity: str = field(repr=False)
    redirect_uri: str = field(repr=False)
    intent: str = field(repr=False)
    response_type: str = field(repr=False)
    scope: tuple[str, ...] = field(repr=False)
    state: str = field(repr=False)
    nonce: str = field(repr=False)
    code_challenge: str = field(repr=False)
    code_challenge_method: str = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not _valid_https_uri(
                self.provider_issuer,
                maximum=2048,
                allow_query=False,
            )
            or not _valid_bounded_text(self.client_identity, maximum=255)
            or not _valid_https_uri(
                self.redirect_uri,
                maximum=None,
                allow_query=True,
            )
            or type(self.intent) is not str
            or self.intent not in _ORDINARY_INTENTS
            or type(self.response_type) is not str
            or self.response_type != "code"
            or type(self.scope) is not tuple
            or self.scope != _SCOPE
            or any(type(value) is not str for value in self.scope)
            or not _canonical_wire(self.state)
            or not _canonical_wire(self.nonce)
            or not _canonical_wire(self.code_challenge)
            or type(self.code_challenge_method) is not str
            or self.code_challenge_method != "S256"
        ):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcAuthorizationRequestIntent redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcTransactionCookieIntent:
    cookie_value: str = field(repr=False)
    expires_at: datetime = field(repr=False)

    def __post_init__(self) -> None:
        try:
            _decode_transaction_cookie_wire(self.cookie_value)
            expires_at = _utc(self.expires_at, message=_INPUT_ERROR)
        except ValueError:
            raise ValueError(_INPUT_ERROR) from None
        object.__setattr__(self, "expires_at", expires_at)

    def __repr__(self) -> str:
        return "<OidcTransactionCookieIntent redacted>"


class OidcInitiationOutcome(Enum):
    STARTED = "started"
    SERVICE_UNAVAILABLE = "service_unavailable"


@dataclass(frozen=True, slots=True, repr=False)
class OidcInitiationResult:
    outcome: OidcInitiationOutcome = field(repr=False)
    authorization_request_intent: OidcAuthorizationRequestIntent | None = field(
        repr=False
    )
    transaction_cookie_intent: OidcTransactionCookieIntent | None = field(repr=False)
    authorization_attempt_id: UUID | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.authorization_attempt_id is not None and (
            type(self.authorization_attempt_id) is not UUID
            or not self.authorization_attempt_id.int
            or self.outcome is not OidcInitiationOutcome.STARTED
        ):
            raise ValueError(_INPUT_ERROR)
        started = (
            type(self.outcome) is OidcInitiationOutcome
            and self.outcome is OidcInitiationOutcome.STARTED
            and type(self.authorization_request_intent)
            is OidcAuthorizationRequestIntent
            and type(self.transaction_cookie_intent) is OidcTransactionCookieIntent
        )
        unavailable = (
            type(self.outcome) is OidcInitiationOutcome
            and self.outcome is OidcInitiationOutcome.SERVICE_UNAVAILABLE
            and self.authorization_request_intent is None
            and self.transaction_cookie_intent is None
        )
        if not (started or unavailable):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcInitiationResult redacted>"


def _validate_request(request: OidcInitiationRequest) -> None:
    if (
        type(request) is not OidcInitiationRequest
        or type(request.intent) is not str
        or request.intent not in _ORDINARY_INTENTS
        or not _valid_destination(request.return_destination)
        or type(request.correlation_id) is not UUID
    ):
        raise ValueError(_INPUT_ERROR)


def _validate_create_result(
    value: object,
    *,
    authorization_attempt_id: UUID,
    created_at: datetime,
    expires_at: datetime,
) -> None:
    if type(value) is not OidcAuthorizationAttemptCreateResult:
        raise ValueError(_INPUT_ERROR)
    if (
        type(value.authorization_attempt_id) is not UUID
        or value.authorization_attempt_id != authorization_attempt_id
        or type(value.created_at) is not datetime
        or _utc(value.created_at, message=_INPUT_ERROR) != created_at
        or type(value.expires_at) is not datetime
        or _utc(value.expires_at, message=_INPUT_ERROR) != expires_at
        or type(value.replayed) is not bool
    ):
        raise ValueError(_INPUT_ERROR)


class OidcAuthorizationInitiationService:
    """Prepare and durably register one provider-neutral OIDC transaction."""

    __slots__ = (
        "_auth_uow_factory",
        "_clock",
        "_entropy_source",
        "_pkce_sealing_keyring",
        "_provider_configuration",
        "_return_destinations",
        "_transaction_hmac_keyring",
        "_uuid_factory",
    )

    def __init__(
        self,
        *,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
        entropy_source: Callable[[int], bytes],
        clock: Callable[[], datetime],
        transaction_hmac_keyring: OidcTransactionHmacKeyring,
        pkce_sealing_keyring: OidcPkceSealingKeyring,
        provider_configuration: OidcInitiationProviderConfiguration,
        return_destinations: frozenset[str],
    ) -> None:
        if (
            not callable(auth_uow_factory)
            or not callable(uuid_factory)
            or not callable(entropy_source)
            or not callable(clock)
            or type(transaction_hmac_keyring) is not OidcTransactionHmacKeyring
            or type(pkce_sealing_keyring) is not OidcPkceSealingKeyring
            or type(provider_configuration) is not OidcInitiationProviderConfiguration
            or type(return_destinations) is not frozenset
            or not return_destinations
            or any(not _valid_destination(value) for value in return_destinations)
        ):
            raise ValueError(_DEPENDENCY_ERROR)
        self._auth_uow_factory = auth_uow_factory
        self._uuid_factory = uuid_factory
        self._entropy_source = entropy_source
        self._clock = clock
        self._transaction_hmac_keyring = transaction_hmac_keyring
        self._pkce_sealing_keyring = pkce_sealing_keyring
        self._provider_configuration = provider_configuration
        self._return_destinations = return_destinations

    def __repr__(self) -> str:
        return "OidcAuthorizationInitiationService()"

    def initiate(
        self,
        request: OidcInitiationRequest,
    ) -> OidcInitiationResult:
        _validate_request(request)
        if request.return_destination not in self._return_destinations:
            raise ValueError(_INPUT_ERROR)
        try:
            observed_at = _utc(self._clock(), message=_INPUT_ERROR)
            expires_at = observed_at + timedelta(minutes=8)
            authorization_attempt_id = self._uuid_factory()
            authorization_started_event_id = self._uuid_factory()
            if (
                type(authorization_attempt_id) is not UUID
                or type(authorization_started_event_id) is not UUID
            ):
                raise ValueError(_INPUT_ERROR)
            self_registration_started_event_id: UUID | None = None
            if request.intent == "sign_up":
                self_registration_started_event_id = self._uuid_factory()
                if type(self_registration_started_event_id) is not UUID:
                    raise ValueError(_INPUT_ERROR)
            transaction_bundle = self._transaction_hmac_keyring._active_bundle()
            sealing_key = self._pkce_sealing_keyring._active_key()
            if (
                type(transaction_bundle) is not _OidcTransactionHmacBundleRecord
                or transaction_bundle.state != "active"
                or type(sealing_key) is not _OidcPkceSealingKeyRecord
                or sealing_key.state != "active"
            ):
                raise ValueError(_INPUT_ERROR)

            entropy_values: list[bytes] = []
            for size in (32, 32, 32, 32, 12):
                value = self._entropy_source(size)
                if type(value) is not bytes or len(value) != size:
                    raise ValueError(_INPUT_ERROR)
                entropy_values.append(memoryview(value).tobytes())
            raw_handle, raw_state, raw_nonce, raw_verifier, aes_nonce = entropy_values

            cookie_value = _encode_transaction_cookie(
                transaction_bundle.bundle_key_id,
                raw_handle,
            )
            state_value = _canonical_base64url_encode(raw_state, decoded_length=32)
            nonce_value = _canonical_base64url_encode(raw_nonce, decoded_length=32)
            verifier = _encode_pkce_verifier(raw_verifier)
            code_challenge = _derive_pkce_challenge(verifier)
            handle_digest = _derive_handle_digest(
                transaction_bundle.handle_key_bytes,
                raw_handle,
            )
            state_digest = _derive_state_digest(
                transaction_bundle.state_key_bytes,
                raw_state,
            )
            nonce_digest = _derive_nonce_digest(
                transaction_bundle.nonce_key_bytes,
                raw_nonce,
            )
            provider = self._provider_configuration
            aad = _build_pkce_aad(
                authorization_attempt_id=authorization_attempt_id,
                provider_issuer=provider.provider_issuer,
                client_identity=provider.client_identity,
                sealing_key_id=sealing_key.key_id,
            )
            sealed_verifier = _seal_pkce_verifier(
                raw_verifier,
                nonce=aes_nonce,
                key_bytes=sealing_key.key_bytes,
                aad=aad,
            )
            authorization_intent = OidcAuthorizationRequestIntent(
                provider_issuer=provider.provider_issuer,
                client_identity=provider.client_identity,
                redirect_uri=provider.redirect_uri,
                intent=request.intent,
                response_type="code",
                scope=_SCOPE,
                state=state_value,
                nonce=nonce_value,
                code_challenge=code_challenge,
                code_challenge_method="S256",
            )
            cookie_intent = OidcTransactionCookieIntent(
                cookie_value=cookie_value,
                expires_at=expires_at,
            )
            started = OidcInitiationResult(
                OidcInitiationOutcome.STARTED,
                authorization_intent,
                cookie_intent,
                authorization_attempt_id,
            )
            unavailable = OidcInitiationResult(
                OidcInitiationOutcome.SERVICE_UNAVAILABLE,
                None,
                None,
            )
        except Exception:
            return OidcInitiationResult(
                OidcInitiationOutcome.SERVICE_UNAVAILABLE,
                None,
                None,
            )

        try:
            with self._auth_uow_factory() as uow:
                try:
                    gateway = uow.gateway
                    create_result = gateway.create_oidc_authorization_attempt(
                        authorization_attempt_id=authorization_attempt_id,
                        handle_digest=handle_digest,
                        provider_issuer=provider.provider_issuer,
                        client_identity=provider.client_identity,
                        intent=cast(Literal["sign_in", "sign_up"], request.intent),
                        state_digest=state_digest,
                        nonce_digest=nonce_digest,
                        sealed_pkce_verifier=sealed_verifier,
                        sealing_key_id=sealing_key.key_id,
                        return_destination=request.return_destination,
                        created_at=observed_at,
                        expires_at=expires_at,
                        correlation_id=request.correlation_id,
                        authorization_started_event_id=authorization_started_event_id,
                        self_registration_started_event_id=(
                            self_registration_started_event_id
                        ),
                    )
                    _validate_create_result(
                        create_result,
                        authorization_attempt_id=authorization_attempt_id,
                        created_at=observed_at,
                        expires_at=expires_at,
                    )
                    if request.revocation_intent is not None:
                        if not isinstance(gateway, RevocationIntentGateway):
                            raise ValueError(_INPUT_ERROR)
                        linked = gateway.session_revocation_intent(
                            replace(
                                request.revocation_intent,
                                authorization_attempt_id=authorization_attempt_id,
                            )
                        )
                        if linked.outcome != "pending":
                            raise ValueError(_INPUT_ERROR)
                except Exception:
                    try:
                        uow.rollback()
                    except Exception:
                        pass
                    return unavailable
                uow.commit()
        except Exception:
            return unavailable
        return started
