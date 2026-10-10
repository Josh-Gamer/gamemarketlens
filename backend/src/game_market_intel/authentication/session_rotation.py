"""Provider-neutral current-session credential rotation service."""

from __future__ import annotations

import hmac
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.csrf import (
    _parse_wire_token as _parse_csrf_wire_token,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
    _SessionMutationAuthorizationMaterial,
)
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    _CurrentApplicationSessionProof,
    _derive_session_digest_advisory_lock_key,
    _derive_user_session_set_advisory_lock_key,
    _IssuedApplicationSessionToken,
)
from game_market_intel.authentication.session_security import (
    _parse_wire_token as _parse_session_wire_token,
)
from game_market_intel.storage.auth import (
    ApplicationSessionRotationRequest,
    ApplicationSessionRotationResult,
    AuthPersistenceUnitOfWork,
)

type CurrentSessionRotationOutcome = Literal[
    "not_applicable",
    "rotated",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]

type CurrentSessionRotationCookieAction = Literal[
    "no_cookie_action",
    "retain_cookie",
    "clear_cookie",
    "replace_cookie",
]

_REPLACEMENT_INTENT_ERROR = "Session credential replacement intent is invalid."
_ROTATION_RESULT_ERROR = "Current session rotation result is invalid."
_ROTATION_CONFIG_ERROR = "Current session rotation service configuration is invalid."
_ROTATION_INPUT_ERROR = "Current session rotation service input is invalid."
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)
_GUARD_RESULT_MATRIX: dict[str, tuple[str, CurrentSessionRotationOutcome]] = {
    "not_applicable": ("no_cookie_action", "not_applicable"),
    "rejected:no_cookie_action": ("no_cookie_action", "rejected"),
    "rejected:retain_cookie": ("retain_cookie", "rejected"),
    "anonymous": ("no_cookie_action", "anonymous"),
    "invalid_session": ("clear_cookie", "invalid_session"),
    "account_unavailable": ("clear_cookie", "account_unavailable"),
    "deletion_pending": ("clear_cookie", "deletion_pending"),
    "service_unavailable": ("retain_cookie", "service_unavailable"),
}


@dataclass(frozen=True, slots=True, repr=False)
class SessionCredentialReplacementIntent:
    session_cookie_value: str = field(repr=False)
    csrf_token: str = field(repr=False)

    def __post_init__(self) -> None:
        try:
            if (
                type(self.session_cookie_value) is not str
                or _parse_session_wire_token(self.session_cookie_value) is None
                or type(self.csrf_token) is not str
                or _parse_csrf_wire_token(self.csrf_token) is None
            ):
                raise ValueError(_REPLACEMENT_INTENT_ERROR)
        except Exception:
            raise ValueError(_REPLACEMENT_INTENT_ERROR) from None

    def __repr__(self) -> str:
        return "SessionCredentialReplacementIntent()"


@dataclass(frozen=True, slots=True)
class CurrentSessionRotationResult:
    outcome: CurrentSessionRotationOutcome
    cookie_action: CurrentSessionRotationCookieAction
    context: SafeAuthenticatedSessionContext | None = field(repr=False)
    replacement_intent: SessionCredentialReplacementIntent | None = field(repr=False)

    def __post_init__(self) -> None:
        try:
            if type(self.outcome) is not str or type(self.cookie_action) is not str:
                raise ValueError(_ROTATION_RESULT_ERROR)
            expected: dict[
                CurrentSessionRotationOutcome,
                tuple[CurrentSessionRotationCookieAction, bool],
            ] = {
                "not_applicable": ("no_cookie_action", False),
                "rotated": ("replace_cookie", True),
                "rejected": ("no_cookie_action", False),
                "anonymous": ("no_cookie_action", False),
                "invalid_session": ("clear_cookie", False),
                "account_unavailable": ("clear_cookie", False),
                "deletion_pending": ("clear_cookie", False),
                "service_unavailable": ("retain_cookie", False),
                "reauthentication_required": ("clear_cookie", False),
            }
            lawful = expected.get(self.outcome)
            if self.outcome == "rejected" and self.cookie_action == "retain_cookie":
                lawful = ("retain_cookie", False)
            if lawful is None or self.cookie_action != lawful[0]:
                raise ValueError(_ROTATION_RESULT_ERROR)
            if lawful[1]:
                if (
                    type(self.context) is not SafeAuthenticatedSessionContext
                    or type(self.replacement_intent)
                    is not SessionCredentialReplacementIntent
                ):
                    raise ValueError(_ROTATION_RESULT_ERROR)
            elif self.context is not None or self.replacement_intent is not None:
                raise ValueError(_ROTATION_RESULT_ERROR)
        except Exception:
            raise ValueError(_ROTATION_RESULT_ERROR) from None


def _closed_result(
    outcome: CurrentSessionRotationOutcome,
    cookie_action: CurrentSessionRotationCookieAction,
) -> CurrentSessionRotationResult:
    return CurrentSessionRotationResult(outcome, cookie_action, None, None)


def _safe_metadata_mapping(value: SafeBrowserClientMetadata) -> Mapping[str, str]:
    browser = value.browser_family
    operating_system = value.operating_system_family
    if browser is not None and (
        type(browser) is not str or browser not in _BROWSER_FAMILIES
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    if operating_system is not None and (
        type(operating_system) is not str
        or operating_system not in _OPERATING_SYSTEM_FAMILIES
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    mapped = {"client_kind": "browser"}
    if browser is not None:
        mapped["browser_family"] = browser
    if operating_system is not None:
        mapped["operating_system_family"] = operating_system
    return mapped


def _utc(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(_ROTATION_INPUT_ERROR)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(_ROTATION_INPUT_ERROR) from None


def _non_authorized_result(
    material: _SessionMutationAuthorizationMaterial,
) -> CurrentSessionRotationResult | None:
    authorization = material.authorization
    if (
        type(authorization) is not SessionMutationAuthorizationResult
        or type(authorization.outcome) is not str
        or type(authorization.cookie_disposition) is not str
        or authorization.outcome == "authorized"
    ):
        return None
    if (
        authorization.context is not None
        or material.current_session_digest is not None
        or material.observed_at is not None
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    key = (
        f"{authorization.outcome}:{authorization.cookie_disposition}"
        if authorization.outcome == "rejected"
        else authorization.outcome
    )
    expected = _GUARD_RESULT_MATRIX.get(key)
    if expected is None or authorization.cookie_disposition != expected[0]:
        raise ValueError(_ROTATION_INPUT_ERROR)
    return _closed_result(expected[1], expected[0])


def _authorized_material(
    material: _SessionMutationAuthorizationMaterial,
) -> tuple[SafeAuthenticatedSessionContext, bytes, datetime]:
    authorization = material.authorization
    if (
        type(authorization) is not SessionMutationAuthorizationResult
        or type(authorization.outcome) is not str
        or type(authorization.cookie_disposition) is not str
        or authorization.outcome != "authorized"
        or authorization.cookie_disposition != "retain_cookie"
        or type(authorization.context) is not SafeAuthenticatedSessionContext
        or type(material.current_session_digest) is not bytes
        or len(material.current_session_digest) != 32
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    context = authorization.context
    if (
        type(context.user_id) is not UUID
        or type(context.session_id) is not UUID
        or type(context.user_role) is not str
        or context.user_role not in {"user", "operator_admin"}
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    created_at = _utc(context.created_at)
    last_seen_at = _utc(context.last_seen_at)
    observed_at = _utc(material.observed_at)
    idle_expires_at = _utc(context.idle_expires_at)
    absolute_expires_at = _utc(context.absolute_expires_at)
    if not (
        created_at
        <= last_seen_at
        <= observed_at
        < idle_expires_at
        <= absolute_expires_at
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    return context, memoryview(material.current_session_digest).tobytes(), observed_at


def _validated_issued_token(
    value: object,
    current_digest: bytes,
) -> _IssuedApplicationSessionToken:
    if type(value) is not _IssuedApplicationSessionToken:
        raise ValueError(_ROTATION_INPUT_ERROR)
    parsed = _parse_session_wire_token(value.wire_token)
    if (
        type(value.wire_token) is not str
        or parsed is None
        or type(value.key_id) is not str
        or parsed[0] != value.key_id
        or type(value.raw_session_bytes) is not bytes
        or len(value.raw_session_bytes) != 32
        or type(value.session_digest) is not bytes
        or len(value.session_digest) != 32
        or not hmac.compare_digest(parsed[1], value.raw_session_bytes)
        or hmac.compare_digest(value.session_digest, current_digest)
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)
    return value


def _validate_rotated_result(
    value: ApplicationSessionRotationResult,
    *,
    context: SafeAuthenticatedSessionContext,
    observed_at: datetime,
    expected_idle_expires_at: datetime,
) -> None:
    from game_market_intel.authentication.research_session_policy import (
        RESEARCH_POLICIES,
    )

    last_seen = _utc(value.last_seen_at)
    idle = _utc(value.idle_expires_at)
    timestamps_valid = (
        observed_at <= last_seen < idle
        and context.idle_expires_at <= idle <= context.absolute_expires_at
        if context.policy_version in RESEARCH_POLICIES
        else last_seen == observed_at and idle == expected_idle_expires_at
    )
    if (
        type(value.outcome) is not str
        or value.outcome != "rotated"
        or type(value.user_id) is not UUID
        or value.user_id != context.user_id
        or type(value.session_id) is not UUID
        or value.session_id != context.session_id
        or not timestamps_valid
        or _utc(value.absolute_expires_at) != _utc(context.absolute_expires_at)
        or type(value.rotation_counter) is not int
        or not 1 <= value.rotation_counter <= 2_147_483_647
    ):
        raise ValueError(_ROTATION_INPUT_ERROR)


def _is_exact_unavailable(value: ApplicationSessionRotationResult) -> bool:
    return (
        type(value.outcome) is str
        and value.outcome == "unavailable"
        and all(
            item is None
            for item in (
                value.user_id,
                value.session_id,
                value.last_seen_at,
                value.idle_expires_at,
                value.absolute_expires_at,
                value.rotation_counter,
            )
        )
    )


class CurrentSessionRotationService:
    __slots__ = (
        "_auth_uow_factory",
        "_mutation_guard",
        "_token_codec",
        "_uuid_factory",
    )

    def __init__(
        self,
        mutation_guard: SessionMutationGuard,
        *,
        token_codec: ApplicationSessionTokenCodec,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
    ) -> None:
        if (
            type(mutation_guard) is not SessionMutationGuard
            or type(token_codec) is not ApplicationSessionTokenCodec
            or not callable(auth_uow_factory)
            or not callable(uuid_factory)
        ):
            raise ValueError(_ROTATION_CONFIG_ERROR)
        try:
            uses_codec = mutation_guard._uses_session_token_codec(token_codec)
        except Exception:
            raise ValueError(_ROTATION_CONFIG_ERROR) from None
        if uses_codec is not True:
            raise ValueError(_ROTATION_CONFIG_ERROR)
        self._mutation_guard = mutation_guard
        self._token_codec = token_codec
        self._auth_uow_factory = auth_uow_factory
        self._uuid_factory = uuid_factory

    def __repr__(self) -> str:
        return "CurrentSessionRotationService()"

    def rotate_current_session(
        self,
        request: SessionMutationRequestMetadata,
        *,
        client_metadata: SafeBrowserClientMetadata,
    ) -> CurrentSessionRotationResult:
        if (
            type(request) is not SessionMutationRequestMetadata
            or type(client_metadata) is not SafeBrowserClientMetadata
        ):
            raise ValueError(_ROTATION_INPUT_ERROR)
        try:
            safe_metadata = _safe_metadata_mapping(client_metadata)
        except Exception:
            return _closed_result("service_unavailable", "retain_cookie")
        try:
            material = self._mutation_guard._authorize_with_mutation_material(request)
            if type(material) is not _SessionMutationAuthorizationMaterial:
                raise ValueError(_ROTATION_INPUT_ERROR)
            non_authorized = _non_authorized_result(material)
            if non_authorized is not None:
                return non_authorized
            context, current_digest, observed_at = _authorized_material(material)
        except Exception:
            return _closed_result("service_unavailable", "retain_cookie")

        try:
            session_rotated_event_id = self._uuid_factory()
            if type(session_rotated_event_id) is not UUID:
                raise ValueError(_ROTATION_INPUT_ERROR)
            issued = _validated_issued_token(
                self._token_codec.issue(),
                current_digest,
            )
            user_session_set_lock = _derive_user_session_set_advisory_lock_key(
                context.user_id
            )
            new_digest_lock = _derive_session_digest_advisory_lock_key(
                issued.session_digest
            )
            from game_market_intel.authentication.research_session_policy import (
                RESEARCH_POLICIES,
            )

            expected_idle_expires_at = (
                context.idle_expires_at
                if context.policy_version in RESEARCH_POLICIES
                else min(
                    observed_at + timedelta(hours=12),
                    _utc(context.absolute_expires_at),
                )
            )
            predicted_context = SafeAuthenticatedSessionContext(
                user_id=context.user_id,
                user_role=context.user_role,
                session_id=context.session_id,
                created_at=_utc(context.created_at),
                last_seen_at=observed_at,
                idle_expires_at=expected_idle_expires_at,
                absolute_expires_at=_utc(context.absolute_expires_at),
                credential_digest=issued.session_digest,
                policy_version=context.policy_version,
            )
            new_proof = _CurrentApplicationSessionProof(
                key_id=issued.key_id,
                raw_session_bytes=issued.raw_session_bytes,
                session_digest=issued.session_digest,
                context=predicted_context,
            )
            replacement_csrf_token = self._mutation_guard._issue_replacement_csrf_token(
                new_proof
            )
            if (
                type(replacement_csrf_token) is not str
                or _parse_csrf_wire_token(replacement_csrf_token) is None
            ):
                raise ValueError(_ROTATION_INPUT_ERROR)
            replacement_intent = SessionCredentialReplacementIntent(
                session_cookie_value=issued.wire_token,
                csrf_token=replacement_csrf_token,
            )
            rotation_request = ApplicationSessionRotationRequest(
                expected_user_id=context.user_id,
                current_session_id=context.session_id,
                current_session_token_hash=current_digest,
                new_session_token_hash=issued.session_digest,
                user_session_set_lock_key=user_session_set_lock,
                new_session_digest_lock_key=new_digest_lock,
                safe_client_metadata=safe_metadata,
                observed_at=observed_at,
                session_rotated_event_id=session_rotated_event_id,
                correlation_id=request.correlation_id,
            )
            success_result = CurrentSessionRotationResult(
                "rotated",
                "replace_cookie",
                predicted_context,
                replacement_intent,
            )
            precommit_failure_result = _closed_result(
                "service_unavailable",
                "retain_cookie",
            )
            postcommit_failure_result = _closed_result(
                "reauthentication_required",
                "clear_cookie",
            )
        except Exception:
            return _closed_result("service_unavailable", "retain_cookie")

        commit_attempted = False
        commit_succeeded = False
        selected_result = precommit_failure_result
        try:
            with self._auth_uow_factory() as uow:
                gateway = uow.gateway
                persistence_result = gateway.rotate_application_session(
                    rotation_request
                )
                if type(persistence_result) is not ApplicationSessionRotationResult:
                    raise ValueError(_ROTATION_INPUT_ERROR)
                if _is_exact_unavailable(persistence_result):
                    uow.rollback()
                    if context.policy_version in RESEARCH_POLICIES:
                        selected_result = _closed_result(
                            "invalid_session", "clear_cookie"
                        )
                else:
                    _validate_rotated_result(
                        persistence_result,
                        context=context,
                        observed_at=observed_at,
                        expected_idle_expires_at=expected_idle_expires_at,
                    )
                    # Concurrent activity can advance I while fixed identity and D stay
                    # unchanged. Publish the transaction's verified deadlines.
                    success_result = replace(
                        success_result,
                        context=replace(
                            predicted_context,
                            last_seen_at=_utc(persistence_result.last_seen_at),
                            idle_expires_at=_utc(persistence_result.idle_expires_at),
                        ),
                    )
                    commit_attempted = True
                    uow.commit()
                    commit_succeeded = True
                    selected_result = success_result
        except Exception:
            if commit_attempted:
                return postcommit_failure_result
            return precommit_failure_result
        if commit_attempted and not commit_succeeded:
            return postcommit_failure_result
        return selected_result
