"""Provider-neutral own-session revocation application service."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.current_session import (
    CookieDisposition,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
    _SessionMutationAuthorizationMaterial,
)
from game_market_intel.authentication.session_revocation_intent import (
    consume_revocation_intent,
)
from game_market_intel.authentication.session_security import (
    _derive_user_session_set_advisory_lock_key,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    AllApplicationSessionsRevocationResult,
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionRevocationResult,
    OtherApplicationSessionRevocationRequest,
    OtherApplicationSessionRevocationResult,
)

type CurrentSessionRevocationOutcome = Literal[
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]

type OtherSessionRevocationOutcome = Literal[
    "reauthentication_required",
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

type AllSessionsRevocationOutcome = Literal[
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]

type _DeniedOutcome = Literal[
    "not_applicable",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

_RESULT_ERROR = "Session revocation result is invalid."
_CONFIG_ERROR = "Own session revocation service configuration is invalid."
_INPUT_ERROR = "Own session revocation service input is invalid."
_USER_ROLES = frozenset({"user", "operator_admin"})
_GUARD_RESULT_MATRIX: dict[str, CookieDisposition] = {
    "not_applicable": "no_cookie_action",
    "rejected:no_cookie_action": "no_cookie_action",
    "rejected:retain_cookie": "retain_cookie",
    "anonymous": "no_cookie_action",
    "invalid_session": "clear_cookie",
    "account_unavailable": "clear_cookie",
    "deletion_pending": "clear_cookie",
    "service_unavailable": "retain_cookie",
}


def _result_is_lawful(
    outcome: object,
    cookie_disposition: object,
    *,
    success_cookie: CookieDisposition,
    allow_reauthentication: bool,
    retain_reauthentication: bool = False,
) -> bool:
    if type(outcome) is not str or type(cookie_disposition) is not str:
        return False
    expected: dict[str, tuple[CookieDisposition, ...]] = {
        "not_applicable": ("no_cookie_action",),
        "revoked": (success_cookie,),
        "rejected": ("no_cookie_action", "retain_cookie"),
        "anonymous": ("no_cookie_action",),
        "invalid_session": ("clear_cookie",),
        "account_unavailable": ("clear_cookie",),
        "deletion_pending": ("clear_cookie",),
        "service_unavailable": ("retain_cookie",),
    }
    if allow_reauthentication:
        expected["reauthentication_required"] = (
            ("retain_cookie",)
            if retain_reauthentication and success_cookie == "retain_cookie"
            else ("clear_cookie", "retain_cookie")
            if retain_reauthentication
            else ("clear_cookie",)
        )
    return cookie_disposition in expected.get(outcome, ())


@dataclass(frozen=True, slots=True)
class CurrentSessionRevocationResult:
    outcome: CurrentSessionRevocationOutcome
    cookie_disposition: CookieDisposition

    def __post_init__(self) -> None:
        if not _result_is_lawful(
            self.outcome,
            self.cookie_disposition,
            success_cookie="clear_cookie",
            allow_reauthentication=True,
        ):
            raise ValueError(_RESULT_ERROR)


@dataclass(frozen=True, slots=True)
class OtherSessionRevocationResult:
    outcome: OtherSessionRevocationOutcome
    cookie_disposition: CookieDisposition

    def __post_init__(self) -> None:
        if not _result_is_lawful(
            self.outcome,
            self.cookie_disposition,
            success_cookie="retain_cookie",
            allow_reauthentication=True,
            retain_reauthentication=True,
        ):
            raise ValueError(_RESULT_ERROR)


@dataclass(frozen=True, slots=True)
class AllSessionsRevocationResult:
    outcome: AllSessionsRevocationOutcome
    cookie_disposition: CookieDisposition

    def __post_init__(self) -> None:
        if not _result_is_lawful(
            self.outcome,
            self.cookie_disposition,
            success_cookie="clear_cookie",
            allow_reauthentication=True,
            retain_reauthentication=True,
        ):
            raise ValueError(_RESULT_ERROR)


def _utc(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(_INPUT_ERROR)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(_INPUT_ERROR) from None


def _non_authorized(
    material: _SessionMutationAuthorizationMaterial,
) -> tuple[_DeniedOutcome, CookieDisposition] | None:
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
        raise ValueError(_INPUT_ERROR)
    key = (
        f"{authorization.outcome}:{authorization.cookie_disposition}"
        if authorization.outcome == "rejected"
        else authorization.outcome
    )
    expected_cookie = _GUARD_RESULT_MATRIX.get(key)
    if expected_cookie is None or authorization.cookie_disposition != expected_cookie:
        raise ValueError(_INPUT_ERROR)
    return authorization.outcome, expected_cookie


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
        raise ValueError(_INPUT_ERROR)
    context = authorization.context
    if (
        type(context.user_id) is not UUID
        or type(context.session_id) is not UUID
        or type(context.user_role) is not str
        or context.user_role not in _USER_ROLES
    ):
        raise ValueError(_INPUT_ERROR)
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
        raise ValueError(_INPUT_ERROR)
    return context, memoryview(material.current_session_digest).tobytes(), observed_at


def _validate_current_revoked(
    value: CurrentApplicationSessionRevocationResult,
    *,
    context: SafeAuthenticatedSessionContext,
    observed_at: datetime,
) -> None:
    if (
        type(value.outcome) is not str
        or value.outcome != "revoked"
        or type(value.user_id) is not UUID
        or value.user_id != context.user_id
        or type(value.session_id) is not UUID
        or value.session_id != context.session_id
        or _utc(value.revoked_at) != observed_at
        or type(value.revocation_reason) is not str
        or value.revocation_reason != "user_logout"
    ):
        raise ValueError(_INPUT_ERROR)


def _current_is_unavailable(value: CurrentApplicationSessionRevocationResult) -> bool:
    return (
        type(value.outcome) is str
        and value.outcome == "unavailable"
        and value.user_id is None
        and value.session_id is None
        and value.revoked_at is None
        and value.revocation_reason is None
    )


def _validate_other_revoked(
    value: OtherApplicationSessionRevocationResult,
    *,
    context: SafeAuthenticatedSessionContext,
    target_session_id: UUID,
    observed_at: datetime,
) -> None:
    if (
        type(value.outcome) is not str
        or value.outcome != "revoked"
        or type(value.user_id) is not UUID
        or value.user_id != context.user_id
        or type(value.session_id) is not UUID
        or value.session_id != target_session_id
        or _utc(value.revoked_at) != observed_at
        or type(value.revocation_reason) is not str
        or value.revocation_reason != "user_revoked_session"
    ):
        raise ValueError(_INPUT_ERROR)


def _other_is_unavailable(value: OtherApplicationSessionRevocationResult) -> bool:
    return (
        type(value.outcome) is str
        and value.outcome == "unavailable"
        and value.user_id is None
        and value.session_id is None
        and value.revoked_at is None
        and value.revocation_reason is None
    )


def _validate_all_revoked(
    value: AllApplicationSessionsRevocationResult,
    *,
    context: SafeAuthenticatedSessionContext,
    observed_at: datetime,
) -> None:
    if (
        type(value.outcome) is not str
        or value.outcome != "revoked"
        or type(value.user_id) is not UUID
        or value.user_id != context.user_id
        or _utc(value.revoked_at) != observed_at
        or type(value.revoked_count) is not int
        or not 1 <= value.revoked_count <= 10
    ):
        raise ValueError(_INPUT_ERROR)


def _all_is_unavailable(value: AllApplicationSessionsRevocationResult) -> bool:
    return (
        type(value.outcome) is str
        and value.outcome == "unavailable"
        and value.user_id is None
        and value.revoked_at is None
        and value.revoked_count is None
    )


class OwnSessionRevocationService:
    __slots__ = (
        "_auth_uow_factory",
        "_mutation_guard",
        "_uuid_factory",
        "_requires_intent",
    )

    def __init__(
        self,
        mutation_guard: SessionMutationGuard,
        *,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
        requires_intent: bool = False,
    ) -> None:
        if (
            type(mutation_guard) is not SessionMutationGuard
            or not callable(auth_uow_factory)
            or not callable(uuid_factory)
        ):
            raise ValueError(_CONFIG_ERROR)
        self._mutation_guard = mutation_guard
        self._auth_uow_factory = auth_uow_factory
        self._uuid_factory = uuid_factory
        if type(requires_intent) is not bool:
            raise ValueError(_CONFIG_ERROR)
        self._requires_intent = requires_intent

    def __repr__(self) -> str:
        return "OwnSessionRevocationService()"

    def revoke_current_session(
        self,
        request: SessionMutationRequestMetadata,
    ) -> CurrentSessionRevocationResult:
        if type(request) is not SessionMutationRequestMetadata:
            raise ValueError(_INPUT_ERROR)
        from game_market_intel.authentication.password_revalidation_scope import (
            completion_scope,
        )

        try:
            with completion_scope():
                material = self._mutation_guard._authorize_with_mutation_material(
                    request
                )
            if type(material) is not _SessionMutationAuthorizationMaterial:
                raise ValueError(_INPUT_ERROR)
            denied = _non_authorized(material)
            if denied is not None:
                return CurrentSessionRevocationResult(*denied)
            context, current_digest, observed_at = _authorized_material(material)
            lock_key = _derive_user_session_set_advisory_lock_key(context.user_id)
            event_id = self._uuid_factory()
            if type(event_id) is not UUID:
                raise ValueError(_INPUT_ERROR)
            persistence_request = CurrentApplicationSessionRevocationRequest(
                expected_user_id=context.user_id,
                current_session_id=context.session_id,
                current_session_token_hash=current_digest,
                user_session_set_lock_key=lock_key,
                observed_at=observed_at,
                session_revoked_event_id=event_id,
                correlation_id=request.correlation_id,
            )
            success = CurrentSessionRevocationResult("revoked", "clear_cookie")
            precommit_failure = CurrentSessionRevocationResult(
                "service_unavailable", "retain_cookie"
            )
            postcommit_failure = CurrentSessionRevocationResult(
                "reauthentication_required", "clear_cookie"
            )
        except Exception:
            return CurrentSessionRevocationResult(
                "service_unavailable", "retain_cookie"
            )

        commit_attempted = False
        commit_succeeded = False
        selected_result = precommit_failure
        try:
            with self._auth_uow_factory() as uow:
                gateway = uow.gateway
                persistence_result = gateway.revoke_current_application_session(
                    persistence_request
                )
                if (
                    type(persistence_result)
                    is not CurrentApplicationSessionRevocationResult
                ):
                    raise ValueError(_INPUT_ERROR)
                if _current_is_unavailable(persistence_result):
                    uow.rollback()
                else:
                    _validate_current_revoked(
                        persistence_result,
                        context=context,
                        observed_at=observed_at,
                    )
                    commit_attempted = True
                    uow.commit()
                    commit_succeeded = True
                    selected_result = success
        except Exception:
            return postcommit_failure if commit_attempted else precommit_failure
        if commit_attempted and not commit_succeeded:
            return postcommit_failure
        return selected_result

    def revoke_other_session(
        self,
        request: SessionMutationRequestMetadata,
        *,
        target_session_id: UUID,
        intent_id: UUID | None = None,
    ) -> OtherSessionRevocationResult:
        if (
            type(request) is not SessionMutationRequestMetadata
            or type(target_session_id) is not UUID
        ):
            raise ValueError(_INPUT_ERROR)
        try:
            material = self._mutation_guard._authorize_with_mutation_material(request)
            if type(material) is not _SessionMutationAuthorizationMaterial:
                raise ValueError(_INPUT_ERROR)
            denied = _non_authorized(material)
            if denied is not None:
                return OtherSessionRevocationResult(*denied)
            context, current_digest, observed_at = _authorized_material(material)
            if target_session_id == context.session_id:
                return OtherSessionRevocationResult("rejected", "retain_cookie")
            lock_key = _derive_user_session_set_advisory_lock_key(context.user_id)
            event_id = self._uuid_factory()
            if type(event_id) is not UUID:
                raise ValueError(_INPUT_ERROR)
            persistence_request = OtherApplicationSessionRevocationRequest(
                expected_user_id=context.user_id,
                current_session_id=context.session_id,
                current_session_token_hash=current_digest,
                target_session_id=target_session_id,
                user_session_set_lock_key=lock_key,
                observed_at=observed_at,
                session_revoked_event_id=event_id,
                correlation_id=request.correlation_id,
            )
            success = OtherSessionRevocationResult("revoked", "retain_cookie")
            precommit_failure = OtherSessionRevocationResult(
                "service_unavailable", "retain_cookie"
            )
            postcommit_failure = OtherSessionRevocationResult(
                "service_unavailable", "retain_cookie"
            )
        except Exception:
            return OtherSessionRevocationResult("service_unavailable", "retain_cookie")

        commit_attempted = False
        commit_succeeded = False
        selected_result = precommit_failure
        try:
            with self._auth_uow_factory() as uow:
                gateway = uow.gateway
                if self._requires_intent:
                    refusal = consume_revocation_intent(
                        gateway,
                        context,
                        current_digest,
                        intent_id,
                        "revoke_other",
                        target_session_id,
                    )
                    if refusal is not None:
                        uow.rollback()
                        return OtherSessionRevocationResult(*refusal)
                persistence_result = gateway.revoke_one_other_own_application_session(
                    persistence_request
                )
                if (
                    type(persistence_result)
                    is not OtherApplicationSessionRevocationResult
                ):
                    raise ValueError(_INPUT_ERROR)
                if _other_is_unavailable(persistence_result):
                    uow.rollback()
                else:
                    _validate_other_revoked(
                        persistence_result,
                        context=context,
                        target_session_id=target_session_id,
                        observed_at=observed_at,
                    )
                    commit_attempted = True
                    uow.commit()
                    commit_succeeded = True
                    selected_result = success
        except Exception:
            return postcommit_failure if commit_attempted else precommit_failure
        if commit_attempted and not commit_succeeded:
            return postcommit_failure
        return selected_result

    def revoke_all_sessions(
        self,
        request: SessionMutationRequestMetadata,
        *,
        intent_id: UUID | None = None,
    ) -> AllSessionsRevocationResult:
        if type(request) is not SessionMutationRequestMetadata:
            raise ValueError(_INPUT_ERROR)
        try:
            material = self._mutation_guard._authorize_with_mutation_material(request)
            if type(material) is not _SessionMutationAuthorizationMaterial:
                raise ValueError(_INPUT_ERROR)
            denied = _non_authorized(material)
            if denied is not None:
                return AllSessionsRevocationResult(*denied)
            context, current_digest, observed_at = _authorized_material(material)
            lock_key = _derive_user_session_set_advisory_lock_key(context.user_id)
            event_id = self._uuid_factory()
            if type(event_id) is not UUID:
                raise ValueError(_INPUT_ERROR)
            persistence_request = AllApplicationSessionsRevocationRequest(
                expected_user_id=context.user_id,
                current_session_id=context.session_id,
                current_session_token_hash=current_digest,
                user_session_set_lock_key=lock_key,
                observed_at=observed_at,
                all_sessions_revoked_event_id=event_id,
                correlation_id=request.correlation_id,
            )
            success = AllSessionsRevocationResult("revoked", "clear_cookie")
            precommit_failure = AllSessionsRevocationResult(
                "service_unavailable", "retain_cookie"
            )
            postcommit_failure = AllSessionsRevocationResult(
                "reauthentication_required", "clear_cookie"
            )
        except Exception:
            return AllSessionsRevocationResult("service_unavailable", "retain_cookie")

        commit_attempted = False
        commit_succeeded = False
        selected_result = precommit_failure
        try:
            with self._auth_uow_factory() as uow:
                gateway = uow.gateway
                if self._requires_intent:
                    refusal = consume_revocation_intent(
                        gateway, context, current_digest, intent_id, "revoke_all", None
                    )
                    if refusal is not None:
                        uow.rollback()
                        return AllSessionsRevocationResult(*refusal)
                persistence_result = gateway.revoke_all_application_sessions(
                    persistence_request
                )
                if (
                    type(persistence_result)
                    is not AllApplicationSessionsRevocationResult
                ):
                    raise ValueError(_INPUT_ERROR)
                if _all_is_unavailable(persistence_result):
                    uow.rollback()
                else:
                    _validate_all_revoked(
                        persistence_result,
                        context=context,
                        observed_at=observed_at,
                    )
                    commit_attempted = True
                    uow.commit()
                    commit_succeeded = True
                    selected_result = success
        except Exception:
            return postcommit_failure if commit_attempted else precommit_failure
        if commit_attempted and not commit_succeeded:
            return postcommit_failure
        return selected_result
