"""Provider-neutral OIDC callback orchestration service."""

from __future__ import annotations

import hmac
import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from functools import partial
from typing import Literal, Protocol, cast
from uuid import UUID

from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy,
    OidcValidatedIdTokenClaims,
    _valid_authentication_methods,
    _valid_issuer,
    _valid_raw_email,
    _valid_subject,
)
from game_market_intel.authentication.oidc_provider import (
    OidcAuthorizationCodeExchangeRequest,
    OidcProtocolOutcome,
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
    OidcTokenExchangeResult,
    _valid_oauth_nqchar,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
    _build_pkce_aad,
    _decode_transaction_cookie,
    _DecodedOidcTransactionCookie,
    _derive_handle_digest,
    _derive_nonce_digest,
    _derive_state_digest,
    _encode_pkce_verifier,
    _OidcTransactionHmacBundleRecord,
    _strict_canonical_base64url_decode,
    _unseal_pkce_verifier_from_keyring,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptFailureResult,
    OidcAuthorizationFailureCategory,
)

_DEPENDENCY_ERROR = "invalid OIDC callback dependency"
_INPUT_ERROR = "invalid OIDC callback input"
_RESULT_ERROR = "invalid OIDC callback result"
_BASE64URL_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
)
_KEY_ID_CHARACTERS = _BASE64URL_CHARACTERS
_RETURN_DESTINATION = re.compile(r"[a-z][a-z0-9_]{0,63}").fullmatch
_ORDINARY_INTENTS = frozenset({"sign_in", "sign_up"})
_FAILURE_CATEGORIES = frozenset(
    {
        "callback_rejected",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "sealed_verifier_unavailable",
    }
)


class OidcProviderCallbackError(Enum):
    ACCESS_DENIED = "access_denied"
    INTERACTION_REQUIRED = "interaction_required"
    LOGIN_REQUIRED = "login_required"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    SERVER_ERROR = "server_error"
    OTHER_PROVIDER_REJECTION = "other_provider_rejection"


class OidcCallbackOutcome(Enum):
    HANDOFF_READY = "handoff_ready"
    RESTART_REQUIRED = "restart_required"
    SERVICE_UNAVAILABLE = "service_unavailable"


class _InvalidTransaction(ValueError):
    """Untrusted transaction material failed validation before persistence."""


class OidcTransactionCookieDisposition(Enum):
    CLEAR_COOKIE = "clear_cookie"


def _valid_transaction_cookie_lexical(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 55
        and value.isascii()
        and value.count(".") == 2
        and not any(character.isspace() for character in value)
        and not any(
            ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
        )
    )


def _valid_canonical_wire_lexical(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 43
        and value.isascii()
        and all(character in _BASE64URL_CHARACTERS for character in value)
    )


def _valid_correlation_id(value: object) -> bool:
    return type(value) is UUID


@dataclass(frozen=True, slots=True, repr=False)
class OidcAuthorizationCodeCallbackRequest:
    transaction_cookie_value: str = field(repr=False)
    state: str = field(repr=False)
    authorization_code: str = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not _valid_transaction_cookie_lexical(self.transaction_cookie_value)
            or not _valid_canonical_wire_lexical(self.state)
            or not _valid_oauth_nqchar(self.authorization_code, maximum=4096)
            or not _valid_correlation_id(self.correlation_id)
        ):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcAuthorizationCodeCallbackRequest redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcProviderErrorCallbackRequest:
    transaction_cookie_value: str = field(repr=False)
    state: str = field(repr=False)
    provider_error: OidcProviderCallbackError = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not _valid_transaction_cookie_lexical(self.transaction_cookie_value)
            or not _valid_canonical_wire_lexical(self.state)
            or type(self.provider_error) is not OidcProviderCallbackError
            or not _valid_correlation_id(self.correlation_id)
        ):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcProviderErrorCallbackRequest redacted>"


type OidcCallbackRequest = (
    OidcAuthorizationCodeCallbackRequest | OidcProviderErrorCallbackRequest
)


@dataclass(frozen=True, slots=True, repr=False)
class OidcTransactionBoundIdentity:
    issuer: str = field(repr=False)
    subject: str = field(repr=False)
    raw_verified_email: str = field(repr=False)
    auth_time: int | None = field(default=None, repr=False)
    issued_at: int | None = field(default=None, repr=False)
    authentication_methods: tuple[str, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        for value in (self.auth_time, self.issued_at):
            if value is not None and (
                type(value) is not int or not 0 <= value <= 253402300799
            ):
                raise ValueError(_RESULT_ERROR)
        if (
            not _valid_issuer(self.issuer)
            or not _valid_subject(self.subject)
            or not _valid_raw_email(self.raw_verified_email)
            or not _valid_authentication_methods(self.authentication_methods)
        ):
            raise ValueError(_RESULT_ERROR)

    def __repr__(self) -> str:
        return "<OidcTransactionBoundIdentity redacted>"


def _valid_return_destination(value: object) -> bool:
    return type(value) is str and _RETURN_DESTINATION(value) is not None


@dataclass(frozen=True, slots=True, repr=False)
class OidcCallbackHandoffMaterial:
    authorization_attempt_id: UUID = field(repr=False)
    intent: Literal["sign_in", "sign_up"] = field(repr=False)
    identity: OidcTransactionBoundIdentity = field(repr=False)
    return_destination: str = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        if (
            type(self.authorization_attempt_id) is not UUID
            or type(self.intent) is not str
            or self.intent not in _ORDINARY_INTENTS
            or type(self.identity) is not OidcTransactionBoundIdentity
            or not _valid_return_destination(self.return_destination)
            or type(self.correlation_id) is not UUID
        ):
            raise ValueError(_RESULT_ERROR)

    def __repr__(self) -> str:
        return "<OidcCallbackHandoffMaterial redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcCallbackResult:
    outcome: OidcCallbackOutcome = field(repr=False)
    transaction_cookie_disposition: OidcTransactionCookieDisposition = field(repr=False)
    handoff_material: OidcCallbackHandoffMaterial | None = field(repr=False)

    def __post_init__(self) -> None:
        handoff_ready = (
            type(self.outcome) is OidcCallbackOutcome
            and self.outcome is OidcCallbackOutcome.HANDOFF_READY
            and type(self.transaction_cookie_disposition)
            is OidcTransactionCookieDisposition
            and self.transaction_cookie_disposition
            is OidcTransactionCookieDisposition.CLEAR_COOKIE
            and type(self.handoff_material) is OidcCallbackHandoffMaterial
        )
        restart_required = (
            type(self.outcome) is OidcCallbackOutcome
            and self.outcome
            in {
                OidcCallbackOutcome.RESTART_REQUIRED,
                OidcCallbackOutcome.SERVICE_UNAVAILABLE,
            }
            and type(self.transaction_cookie_disposition)
            is OidcTransactionCookieDisposition
            and self.transaction_cookie_disposition
            is OidcTransactionCookieDisposition.CLEAR_COOKIE
            and self.handoff_material is None
        )
        if not (handoff_ready or restart_required):
            raise ValueError(_RESULT_ERROR)

    def __repr__(self) -> str:
        return "<OidcCallbackResult redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class _ConsumedCallbackMaterial:
    authorization_attempt_id: UUID
    provider_issuer: str
    client_identity: str
    intent: Literal["sign_in", "sign_up"]
    nonce_digest: bytes
    sealed_pkce_verifier: bytes
    sealing_key_id: str
    return_destination: str
    consumed_at: datetime


def _restart_result(*, unavailable: bool = False) -> OidcCallbackResult:
    return OidcCallbackResult(
        OidcCallbackOutcome.SERVICE_UNAVAILABLE
        if unavailable
        else OidcCallbackOutcome.RESTART_REQUIRED,
        OidcTransactionCookieDisposition.CLEAR_COOKIE,
        None,
    )


def _utc(value: object, *, message: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(message)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(message) from None


def _validate_callback_request(request: object) -> None:
    if type(request) is OidcAuthorizationCodeCallbackRequest:
        if (
            not _valid_transaction_cookie_lexical(request.transaction_cookie_value)
            or not _valid_canonical_wire_lexical(request.state)
            or not _valid_oauth_nqchar(request.authorization_code, maximum=4096)
            or not _valid_correlation_id(request.correlation_id)
        ):
            raise ValueError(_INPUT_ERROR)
        return
    if type(request) is OidcProviderErrorCallbackRequest:
        if (
            not _valid_transaction_cookie_lexical(request.transaction_cookie_value)
            or not _valid_canonical_wire_lexical(request.state)
            or type(request.provider_error) is not OidcProviderCallbackError
            or not _valid_correlation_id(request.correlation_id)
        ):
            raise ValueError(_INPUT_ERROR)
        return
    raise ValueError(_INPUT_ERROR)


def _valid_sync_callable(value: object) -> bool:
    call_method = getattr(value, "__call__", None)
    return (
        callable(value)
        and not inspect.iscoroutinefunction(value)
        and not inspect.iscoroutinefunction(call_method)
    )


def _valid_key_id(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 16
        and value.isascii()
        and all(character in _KEY_ID_CHARACTERS for character in value)
    )


def _copy_exact_bytes(value: object, *, length: int) -> bytes:
    if type(value) is not bytes or len(value) != length:
        raise ValueError(_INPUT_ERROR)
    return memoryview(value).tobytes()


def _unavailable_consume_result(value: object) -> bool:
    return (
        type(value) is OidcAuthorizationAttemptConsumeResult
        and type(value.outcome) is str
        and value.outcome == "unavailable"
        and value.authorization_attempt_id is None
        and value.provider_issuer is None
        and value.client_identity is None
        and value.intent is None
        and value.nonce_digest is None
        and value.sealed_pkce_verifier is None
        and value.sealing_key_id is None
        and value.return_destination is None
        and value.created_at is None
        and value.expires_at is None
        and value.consumed_at is None
    )


def _validate_consumed_result(
    value: object,
    *,
    expected_provider_issuer: str,
    expected_client_identity: str,
    observed_at: datetime,
) -> _ConsumedCallbackMaterial:
    if (
        type(value) is not OidcAuthorizationAttemptConsumeResult
        or type(value.outcome) is not str
        or value.outcome != "consumed"
        or type(value.authorization_attempt_id) is not UUID
        or type(value.provider_issuer) is not str
        or value.provider_issuer != expected_provider_issuer
        or type(value.client_identity) is not str
        or value.client_identity != expected_client_identity
        or type(value.intent) is not str
        or value.intent not in _ORDINARY_INTENTS
        or not _valid_key_id(value.sealing_key_id)
        or not _valid_return_destination(value.return_destination)
    ):
        raise ValueError(_INPUT_ERROR)
    nonce_digest = _copy_exact_bytes(value.nonce_digest, length=32)
    sealed_verifier = _copy_exact_bytes(value.sealed_pkce_verifier, length=61)
    if sealed_verifier[0] != 1:
        raise ValueError(_INPUT_ERROR)
    created_at = _utc(value.created_at, message=_INPUT_ERROR)
    expires_at = _utc(value.expires_at, message=_INPUT_ERROR)
    consumed_at = _utc(value.consumed_at, message=_INPUT_ERROR)
    try:
        expected_expiry = created_at + timedelta(minutes=8)
    except (OverflowError, ValueError):
        raise ValueError(_INPUT_ERROR) from None
    if (
        expires_at != expected_expiry
        or not created_at <= consumed_at < expires_at
        or consumed_at != observed_at
    ):
        raise ValueError(_INPUT_ERROR)
    return _ConsumedCallbackMaterial(
        authorization_attempt_id=value.authorization_attempt_id,
        provider_issuer=value.provider_issuer,
        client_identity=value.client_identity,
        intent=cast(Literal["sign_in", "sign_up"], value.intent),
        nonce_digest=nonce_digest,
        sealed_pkce_verifier=sealed_verifier,
        sealing_key_id=cast(str, value.sealing_key_id),
        return_destination=cast(str, value.return_destination),
        consumed_at=consumed_at,
    )


def _provider_error_category(
    value: OidcProviderCallbackError,
) -> OidcAuthorizationFailureCategory:
    if value in {
        OidcProviderCallbackError.TEMPORARILY_UNAVAILABLE,
        OidcProviderCallbackError.SERVER_ERROR,
    }:
        return "provider_unavailable"
    return "provider_rejected"


def _exchange_failure_category(
    value: object,
) -> OidcAuthorizationFailureCategory | None:
    if (
        type(value) is not OidcTokenExchangeResult
        or type(value.outcome) is not OidcProtocolOutcome
    ):
        return "provider_unavailable"
    if value.outcome is OidcProtocolOutcome.AVAILABLE:
        if type(value.validated_claims) is not OidcValidatedIdTokenClaims:
            return "provider_unavailable"
        try:
            value.validated_claims.__post_init__()
        except Exception:
            return "provider_unavailable"
        return None
    if value.validated_claims is not None:
        return "provider_unavailable"
    if value.outcome is OidcProtocolOutcome.PROVIDER_UNAVAILABLE:
        return "provider_unavailable"
    if value.outcome is OidcProtocolOutcome.PROVIDER_REJECTED:
        return "provider_rejected"
    if value.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED:
        return "token_validation_failed"
    if value.outcome is OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE:
        return "provider_unavailable"
    return "provider_unavailable"


class OidcCallbackSyncExecutor(Protocol):
    """Execute one complete synchronous callback step without exposing its data."""

    async def run[T](self, operation: Callable[[], T]) -> T: ...


class _InlineCallbackExecutor:
    async def run[T](self, operation: Callable[[], T]) -> T:
        return operation()


class OidcCallbackOrchestrationService:
    """Consume one OIDC attempt and produce a private Runtime-4 handoff."""

    __slots__ = (
        "_auth_uow_factory",
        "_client_identity",
        "_executor",
        "_pkce_sealing_keyring",
        "_provider_adapter",
        "_provider_issuer",
        "_transaction_hmac_keyring",
        "_uuid_factory",
        "_wall_clock",
    )

    def __init__(
        self,
        *,
        transaction_hmac_keyring: OidcTransactionHmacKeyring,
        pkce_sealing_keyring: OidcPkceSealingKeyring,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        provider_adapter: OidcProviderProtocolAdapter,
        wall_clock: Callable[[], datetime],
        uuid_factory: Callable[[], UUID],
        executor: OidcCallbackSyncExecutor | None = None,
    ) -> None:
        if (
            type(transaction_hmac_keyring) is not OidcTransactionHmacKeyring
            or type(pkce_sealing_keyring) is not OidcPkceSealingKeyring
            or not _valid_sync_callable(auth_uow_factory)
            or type(provider_adapter) is not OidcProviderProtocolAdapter
            or not _valid_sync_callable(wall_clock)
            or not _valid_sync_callable(uuid_factory)
            or (
                executor is not None
                and not inspect.iscoroutinefunction(getattr(executor, "run", None))
            )
        ):
            raise ValueError(_DEPENDENCY_ERROR)
        provider_configuration = provider_adapter._provider_configuration
        token_client_credential = provider_adapter._token_client_credential
        provider_claim_policy = provider_adapter._provider_claim_policy
        if (
            type(provider_adapter._closed) is not bool
            or provider_adapter._closed
            or type(provider_configuration) is not OidcInitiationProviderConfiguration
            or type(token_client_credential) is not OidcTokenClientCredential
            or type(provider_claim_policy) is not OidcProviderClaimPolicy
            or type(provider_configuration.provider_issuer) is not str
            or type(provider_configuration.client_identity) is not str
            or token_client_credential.client_identity
            != provider_configuration.client_identity
        ):
            raise ValueError(_DEPENDENCY_ERROR)
        self._transaction_hmac_keyring = transaction_hmac_keyring
        self._pkce_sealing_keyring = pkce_sealing_keyring
        self._auth_uow_factory = auth_uow_factory
        self._executor = _InlineCallbackExecutor() if executor is None else executor
        self._provider_adapter = provider_adapter
        self._wall_clock = wall_clock
        self._uuid_factory = uuid_factory
        self._provider_issuer = provider_configuration.provider_issuer
        self._client_identity = provider_configuration.client_identity

    def __repr__(self) -> str:
        return "OidcCallbackOrchestrationService()"

    def _consume_callback(
        self,
        request: OidcCallbackRequest,
    ) -> tuple[_ConsumedCallbackMaterial, _OidcTransactionHmacBundleRecord] | None:
        observed_at = _utc(self._wall_clock(), message=_INPUT_ERROR)
        try:
            decoded, transaction_bundle = _decode_transaction_cookie(
                request.transaction_cookie_value,
                keyring=self._transaction_hmac_keyring,
                observed_at=observed_at,
            )
            raw_state = _strict_canonical_base64url_decode(
                request.state,
                decoded_length=32,
            )
        except ValueError:
            raise _InvalidTransaction(_INPUT_ERROR) from None
        if (
            type(decoded) is not _DecodedOidcTransactionCookie
            or type(transaction_bundle) is not _OidcTransactionHmacBundleRecord
        ):
            raise ValueError(_INPUT_ERROR)
        raw_handle = _copy_exact_bytes(decoded.raw_handle, length=32)
        handle_digest = _derive_handle_digest(
            transaction_bundle.handle_key_bytes,
            raw_handle,
        )
        state_digest = _derive_state_digest(
            transaction_bundle.state_key_bytes,
            raw_state,
        )
        _copy_exact_bytes(handle_digest, length=32)
        _copy_exact_bytes(state_digest, length=32)
        audit_event_id = self._uuid_factory()
        if type(audit_event_id) is not UUID:
            raise ValueError(_INPUT_ERROR)

        precommit_failed = False
        consume_commit_attempted = False
        consume_commit_succeeded = False
        consume_close_succeeded = False
        consumed_material: _ConsumedCallbackMaterial | None = None
        with self._auth_uow_factory() as unit_of_work:
            try:
                gateway = unit_of_work.gateway
                result = gateway.consume_oidc_authorization_attempt(
                    handle_digest=handle_digest,
                    state_digest=state_digest,
                    observed_at=observed_at,
                    audit_event_id=audit_event_id,
                    correlation_id=request.correlation_id,
                )
                if _unavailable_consume_result(result):
                    consume_commit_attempted = True
                    unit_of_work.commit()
                    consume_commit_succeeded = True
                else:
                    consumed_material = _validate_consumed_result(
                        result,
                        expected_provider_issuer=self._provider_issuer,
                        expected_client_identity=self._client_identity,
                        observed_at=observed_at,
                    )
                    consume_commit_attempted = True
                    unit_of_work.commit()
                    consume_commit_succeeded = True
            except Exception:
                precommit_failed = not consume_commit_attempted
                if precommit_failed:
                    try:
                        unit_of_work.rollback()
                    except Exception:
                        pass
                raise
        consume_close_succeeded = True
        if (
            not consume_commit_attempted
            or not consume_commit_succeeded
            or not consume_close_succeeded
            or consumed_material is None
        ):
            return None
        return consumed_material, transaction_bundle

    def _record_terminal_failure(
        self,
        *,
        material: _ConsumedCallbackMaterial,
        failure_category: OidcAuthorizationFailureCategory,
        correlation_id: UUID,
    ) -> None:
        try:
            if (
                type(failure_category) is not str
                or failure_category not in _FAILURE_CATEGORIES
            ):
                return
            failure_time = _utc(self._wall_clock(), message=_INPUT_ERROR)
            if failure_time < material.consumed_at:
                return
            audit_event_id = self._uuid_factory()
            if type(audit_event_id) is not UUID:
                return
            failure_commit_attempted = False
            failure_rollback_attempted = False
            with self._auth_uow_factory() as unit_of_work:
                try:
                    result = (
                        unit_of_work.gateway.record_oidc_authorization_attempt_failure(
                            authorization_attempt_id=material.authorization_attempt_id,
                            failure_category=failure_category,
                            observed_at=failure_time,
                            audit_event_id=audit_event_id,
                            correlation_id=correlation_id,
                        )
                    )
                    valid_common = (
                        type(result) is OidcAuthorizationAttemptFailureResult
                        and type(result.outcome) is str
                        and type(result.replayed) is bool
                    )
                    if valid_common and result.outcome == "failed":
                        failed_at = _utc(result.failed_at, message=_INPUT_ERROR)
                        if failed_at != failure_time:
                            raise ValueError(_INPUT_ERROR)
                        failure_commit_attempted = True
                        unit_of_work.commit()
                    elif (
                        valid_common
                        and result.outcome == "unavailable"
                        and result.failed_at is None
                        and result.replayed is False
                    ):
                        failure_rollback_attempted = True
                        unit_of_work.rollback()
                    else:
                        failure_rollback_attempted = True
                        unit_of_work.rollback()
                except Exception:
                    if not failure_commit_attempted and not failure_rollback_attempted:
                        try:
                            unit_of_work.rollback()
                        except Exception:
                            pass
                    raise
        except Exception:
            return

    async def _terminal_failure(
        self,
        material: _ConsumedCallbackMaterial,
        category: OidcAuthorizationFailureCategory,
        correlation_id: UUID,
    ) -> OidcCallbackResult:
        # Audit and executor failures cannot replace the original classification.
        try:
            await self._executor.run(
                partial(
                    self._record_terminal_failure,
                    material=material,
                    failure_category=category,
                    correlation_id=correlation_id,
                )
            )
        except Exception:
            pass
        return _restart_result(
            unavailable=category
            in {"provider_unavailable", "sealed_verifier_unavailable"}
        )

    async def complete_callback(
        self,
        request: OidcCallbackRequest,
    ) -> OidcCallbackResult:
        _validate_callback_request(request)
        try:
            consumed_state = await self._executor.run(
                partial(self._consume_callback, request)
            )
        except _InvalidTransaction:
            return _restart_result()
        except Exception:
            return _restart_result(unavailable=True)
        if consumed_state is None:
            return _restart_result()
        material, transaction_bundle = consumed_state

        if type(request) is OidcProviderErrorCallbackRequest:
            return await self._terminal_failure(
                material,
                _provider_error_category(request.provider_error),
                request.correlation_id,
            )

        assert type(request) is OidcAuthorizationCodeCallbackRequest
        try:
            aad = _build_pkce_aad(
                authorization_attempt_id=material.authorization_attempt_id,
                provider_issuer=material.provider_issuer,
                client_identity=material.client_identity,
                sealing_key_id=material.sealing_key_id,
            )
            raw_verifier = _unseal_pkce_verifier_from_keyring(
                material.sealed_pkce_verifier,
                sealing_key_id=material.sealing_key_id,
                keyring=self._pkce_sealing_keyring,
                observed_at=material.consumed_at,
                aad=aad,
            )
            raw_verifier = _copy_exact_bytes(raw_verifier, length=32)
            canonical_verifier = _encode_pkce_verifier(raw_verifier)
            if not _valid_canonical_wire_lexical(canonical_verifier):
                raise ValueError(_INPUT_ERROR)
            exchange_request = OidcAuthorizationCodeExchangeRequest(
                authorization_code=request.authorization_code,
                pkce_verifier=canonical_verifier,
            )
        except Exception:
            return await self._terminal_failure(
                material, "sealed_verifier_unavailable", request.correlation_id
            )

        try:
            exchange_result = await self._provider_adapter.exchange_authorization_code(
                exchange_request
            )
        except Exception:
            return await self._terminal_failure(
                material, "provider_unavailable", request.correlation_id
            )

        failure_category = _exchange_failure_category(exchange_result)
        if failure_category is not None:
            return await self._terminal_failure(
                material, failure_category, request.correlation_id
            )

        try:
            claims = exchange_result.validated_claims
            assert type(claims) is OidcValidatedIdTokenClaims
            if claims.issuer != material.provider_issuer:
                raise _InvalidTransaction(_INPUT_ERROR)
            raw_nonce = _strict_canonical_base64url_decode(
                claims.nonce,
                decoded_length=32,
            )
            derived_nonce_digest = _derive_nonce_digest(
                transaction_bundle.nonce_key_bytes,
                raw_nonce,
            )
            derived_nonce_digest = _copy_exact_bytes(derived_nonce_digest, length=32)
            if not hmac.compare_digest(derived_nonce_digest, material.nonce_digest):
                raise _InvalidTransaction(_INPUT_ERROR)
            identity = OidcTransactionBoundIdentity(
                issuer=claims.issuer,
                subject=claims.subject,
                raw_verified_email=claims.verified_email,
                auth_time=claims.auth_time,
                issued_at=claims.issued_at,
                authentication_methods=claims.authentication_methods,
            )
            handoff = OidcCallbackHandoffMaterial(
                authorization_attempt_id=material.authorization_attempt_id,
                intent=material.intent,
                identity=identity,
                return_destination=material.return_destination,
                correlation_id=request.correlation_id,
            )
            return OidcCallbackResult(
                OidcCallbackOutcome.HANDOFF_READY,
                OidcTransactionCookieDisposition.CLEAR_COOKIE,
                handoff,
            )
        except _InvalidTransaction:
            return await self._terminal_failure(
                material, "token_validation_failed", request.correlation_id
            )
        except Exception:
            return await self._terminal_failure(
                material, "provider_unavailable", request.correlation_id
            )
