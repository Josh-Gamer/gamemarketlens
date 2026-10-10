"""Provider-neutral current application-session resolution and touch service."""

from __future__ import annotations

import typing
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.research_session_policy import (
    POLICIES,
    RESEARCH_POLICIES,
    V1,
    idle_seconds,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    _CurrentApplicationSessionProof,
    _derive_user_session_set_advisory_lock_key,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionTouchRequest,
    CurrentApplicationSessionTouchResult,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthPersistenceUnitOfWork,
)

type CurrentSessionOutcome = Literal[
    "anonymous",
    "authenticated",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]
type CookieDisposition = Literal[
    "no_cookie_action",
    "retain_cookie",
    "clear_cookie",
]

_SERVICE_CONFIG_ERROR = "Current session service configuration is invalid."
_SERVICE_INPUT_ERROR = "Current session service input is invalid."
_USER_ROLES = frozenset({"user", "operator_admin"})
_USER_STATUSES = frozenset({"active", "disabled", "deletion_pending", "deleted"})


def _utc(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(_SERVICE_CONFIG_ERROR) from None


def _optional_utc(value: object) -> datetime | None:
    return None if value is None else _utc(value)


@dataclass(frozen=True, slots=True)
class SafeAuthenticatedSessionContext:
    user_id: UUID = field(repr=False)
    user_role: Literal["user", "operator_admin"]
    session_id: UUID = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    credential_digest: bytes | None = field(default=None, repr=False)
    policy_version: str = V1

    def __post_init__(self) -> None:
        if self.policy_version not in POLICIES:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if self.credential_digest is not None and (
            type(self.credential_digest) is not bytes
            or len(self.credential_digest) != 32
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if type(self.user_id) is not UUID or type(self.session_id) is not UUID:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if type(self.user_role) is not str or self.user_role not in _USER_ROLES:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        for name in (
            "created_at",
            "last_seen_at",
            "idle_expires_at",
            "absolute_expires_at",
        ):
            object.__setattr__(self, name, _utc(getattr(self, name)))
        if not (
            self.created_at
            <= self.last_seen_at
            < self.idle_expires_at
            <= self.absolute_expires_at
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)


@dataclass(frozen=True, slots=True)
class CurrentSessionResolution:
    outcome: CurrentSessionOutcome
    cookie_disposition: CookieDisposition
    context: SafeAuthenticatedSessionContext | None = field(repr=False)

    def __post_init__(self) -> None:
        exact = {
            "anonymous": ("no_cookie_action", False),
            "authenticated": ("retain_cookie", True),
            "invalid_session": ("clear_cookie", False),
            "account_unavailable": ("clear_cookie", False),
            "deletion_pending": ("clear_cookie", False),
            "service_unavailable": ("retain_cookie", False),
        }
        expected = exact.get(self.outcome)
        if expected is None or self.cookie_disposition != expected[0]:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if expected[1]:
            if type(self.context) is not SafeAuthenticatedSessionContext:
                raise ValueError(_SERVICE_CONFIG_ERROR)
        elif self.context is not None:
            raise ValueError(_SERVICE_CONFIG_ERROR)


@dataclass(frozen=True, slots=True)
class _CurrentSessionProofResolution:
    resolution: CurrentSessionResolution
    proof: _CurrentApplicationSessionProof | None = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.resolution) is not CurrentSessionResolution:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if self.resolution.outcome == "authenticated":
            if (
                type(self.proof) is not _CurrentApplicationSessionProof
                or self.proof.context != self.resolution.context
            ):
                raise ValueError(_SERVICE_CONFIG_ERROR)
        elif self.proof is not None:
            raise ValueError(_SERVICE_CONFIG_ERROR)


def _resolution(outcome: CurrentSessionOutcome) -> CurrentSessionResolution:
    dispositions: dict[CurrentSessionOutcome, CookieDisposition] = {
        "anonymous": "no_cookie_action",
        "authenticated": "retain_cookie",
        "invalid_session": "clear_cookie",
        "account_unavailable": "clear_cookie",
        "deletion_pending": "clear_cookie",
        "service_unavailable": "retain_cookie",
    }
    return CurrentSessionResolution(outcome, dispositions[outcome], None)


@dataclass(frozen=True, slots=True)
class _ValidatedProjection:
    session_id: UUID
    user_id: UUID
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked_at: datetime | None
    user_role: Literal["user", "operator_admin"]
    user_status: Literal["active", "disabled", "deletion_pending", "deleted"]
    user_updated_at: datetime
    user_deleted_at: datetime | None


def _validate_projection(
    projection: object,
    observed_at: datetime,
) -> _ValidatedProjection:
    if type(projection) is not PreAuthApplicationSessionProjection:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if type(projection.session_id) is not UUID or type(projection.user_id) is not UUID:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if type(projection.user_role) is not str or projection.user_role not in _USER_ROLES:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if (
        type(projection.user_status) is not str
        or projection.user_status not in _USER_STATUSES
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    created_at = _utc(projection.created_at)
    last_seen_at = _utc(projection.last_seen_at)
    idle_expires_at = _utc(projection.idle_expires_at)
    absolute_expires_at = _utc(projection.absolute_expires_at)
    revoked_at = _optional_utc(projection.revoked_at)
    user_updated_at = _utc(projection.user_updated_at)
    user_deleted_at = _optional_utc(projection.user_deleted_at)
    if (
        created_at > last_seen_at
        or last_seen_at > observed_at
        or idle_expires_at > absolute_expires_at
        or user_updated_at > observed_at
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if projection.user_status == "deleted":
        if user_deleted_at is None or user_deleted_at > observed_at:
            raise ValueError(_SERVICE_CONFIG_ERROR)
    elif user_deleted_at is not None:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    return _ValidatedProjection(
        session_id=projection.session_id,
        user_id=projection.user_id,
        created_at=created_at,
        last_seen_at=last_seen_at,
        idle_expires_at=idle_expires_at,
        absolute_expires_at=absolute_expires_at,
        revoked_at=revoked_at,
        user_role=projection.user_role,
        user_status=projection.user_status,
        user_updated_at=user_updated_at,
        user_deleted_at=user_deleted_at,
    )


def _classify_projection(
    projection: _ValidatedProjection,
    observed_at: datetime,
) -> CurrentSessionOutcome | None:
    if projection.user_status in {"disabled", "deleted"}:
        return "account_unavailable"
    if projection.user_status == "deletion_pending":
        return "deletion_pending"
    if projection.revoked_at is not None:
        return "invalid_session"
    if projection.idle_expires_at <= observed_at:
        return "invalid_session"
    if projection.absolute_expires_at <= observed_at:
        return "invalid_session"
    return None


def _validate_touch_result(
    result: object,
    projection: _ValidatedProjection,
    observed_at: datetime,
) -> tuple[datetime, datetime] | None:
    if type(result) is not CurrentApplicationSessionTouchResult:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if result.outcome == "unavailable":
        return None
    if result.outcome != "available":
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if (
        result.user_id != projection.user_id
        or result.session_id != projection.session_id
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    last_seen_at = _utc(result.last_seen_at)
    idle_expires_at = _utc(result.idle_expires_at)
    if result.database_checked_at is not None:
        checked_at = _utc(result.database_checked_at)
        if (
            result.policy_version not in POLICIES
            or not projection.last_seen_at <= last_seen_at <= checked_at
            or not checked_at < idle_expires_at <= projection.absolute_expires_at
            or idle_expires_at < projection.idle_expires_at
            or (
                result.policy_version in RESEARCH_POLICIES
                and idle_expires_at
                > min(
                    checked_at + timedelta(seconds=idle_seconds(result.policy_version)),
                    projection.absolute_expires_at,
                )
            )
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
        return last_seen_at, idle_expires_at
    if result.policy_version != V1:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if result.timestamps_updated:
        try:
            expected_idle = min(
                observed_at + timedelta(hours=12),
                projection.absolute_expires_at,
            )
        except (OverflowError, ValueError):
            raise ValueError(_SERVICE_CONFIG_ERROR) from None
        if (
            last_seen_at != observed_at
            or idle_expires_at != expected_idle
            or last_seen_at < projection.last_seen_at
            or idle_expires_at < projection.idle_expires_at
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
    else:
        try:
            coalescing_boundary = last_seen_at + timedelta(minutes=5)
        except (OverflowError, ValueError):
            raise ValueError(_SERVICE_CONFIG_ERROR) from None
        if not (
            projection.last_seen_at <= last_seen_at <= observed_at
            and observed_at < coalescing_boundary
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
    if not (last_seen_at < idle_expires_at <= projection.absolute_expires_at):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    return last_seen_at, idle_expires_at


class CurrentSessionService:
    """Resolve one already-selected Cookie value into a closed safe result."""

    __slots__ = (
        "_auth_uow_factory",
        "_clock",
        "_pre_auth_uow_factory",
        "_token_codec",
        "_uuid_factory",
    )

    def __init__(
        self,
        token_codec: ApplicationSessionTokenCodec,
        *,
        pre_auth_uow_factory: typing.Callable[[], PreAuthPersistenceUnitOfWork],
        auth_uow_factory: typing.Callable[[], AuthPersistenceUnitOfWork],
        clock: typing.Callable[[], datetime],
        uuid_factory: typing.Callable[[], UUID],
    ) -> None:
        if type(token_codec) is not ApplicationSessionTokenCodec or not all(
            callable(dependency)
            for dependency in (
                pre_auth_uow_factory,
                auth_uow_factory,
                clock,
                uuid_factory,
            )
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
        self._token_codec = token_codec
        self._pre_auth_uow_factory = pre_auth_uow_factory
        self._auth_uow_factory = auth_uow_factory
        self._clock = clock
        self._uuid_factory = uuid_factory

    def __repr__(self) -> str:
        return "CurrentSessionService()"

    def resolve(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
        business_activity: bool = False,
    ) -> CurrentSessionResolution:
        proof_resolution = self._resolve_with_proof(
            session_cookie,
            correlation_id=correlation_id,
            business_activity=business_activity,
        )
        return proof_resolution.resolution

    def _resolve_with_proof(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
        business_activity: bool = False,
    ) -> _CurrentSessionProofResolution:
        if type(business_activity) is not bool:
            raise ValueError(_SERVICE_INPUT_ERROR)
        if type(correlation_id) is not UUID or (
            session_cookie is not None and type(session_cookie) is not str
        ):
            raise ValueError(_SERVICE_INPUT_ERROR)
        try:
            observed_at = _utc(self._clock())
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        if session_cookie is None:
            return _CurrentSessionProofResolution(_resolution("anonymous"), None)
        try:
            decoded_and_digest = self._token_codec.decode_and_digest(
                session_cookie,
                observed_at=observed_at,
            )
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        if decoded_and_digest is None:
            return _CurrentSessionProofResolution(
                _resolution("invalid_session"),
                None,
            )
        decoded, session_digest = decoded_and_digest
        try:
            with self._pre_auth_uow_factory() as pre_auth_uow:
                projection_value = pre_auth_uow.resolver.resolve_application_session(
                    session_digest
                )
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        if projection_value is None:
            return _CurrentSessionProofResolution(
                _resolution("invalid_session"),
                None,
            )
        try:
            observed_at = _utc(self._clock())
            projection = _validate_projection(projection_value, observed_at)
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        classified = _classify_projection(projection, observed_at)
        if classified is not None:
            return _CurrentSessionProofResolution(_resolution(classified), None)
        try:
            lock_key = _derive_user_session_set_advisory_lock_key(projection.user_id)
            event_id = self._uuid_factory()
            if type(event_id) is not UUID:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            request = CurrentApplicationSessionTouchRequest(
                expected_user_id=projection.user_id,
                current_session_id=projection.session_id,
                current_session_token_hash=session_digest,
                user_session_set_lock_key=lock_key,
                observed_at=observed_at,
                session_touched_event_id=event_id,
                business_activity=business_activity,
                correlation_id=correlation_id,
            )
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        try:
            with self._auth_uow_factory() as auth_uow:
                result = auth_uow.gateway.touch_current_application_session(request)
                validated = _validate_touch_result(result, projection, observed_at)
                if validated is None:
                    auth_uow.rollback()
                    return _CurrentSessionProofResolution(
                        _resolution("invalid_session"),
                        None,
                    )
                auth_uow.commit()
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
        last_seen_at, idle_expires_at = validated
        try:
            context = SafeAuthenticatedSessionContext(
                user_id=projection.user_id,
                user_role=projection.user_role,
                session_id=projection.session_id,
                created_at=projection.created_at,
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                absolute_expires_at=projection.absolute_expires_at,
                credential_digest=session_digest,
                policy_version=result.policy_version,
            )
            proof = _CurrentApplicationSessionProof(
                key_id=decoded.key_id,
                raw_session_bytes=decoded.raw_session_bytes,
                session_digest=session_digest,
                context=context,
            )
            resolution = CurrentSessionResolution(
                "authenticated",
                "retain_cookie",
                context,
            )
            return _CurrentSessionProofResolution(resolution, proof)
        except Exception:
            return _CurrentSessionProofResolution(
                _resolution("service_unavailable"),
                None,
            )
