"""Owner-safe active application-session inventory service."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    CookieDisposition,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.storage.account_records import (
    ApplicationSessionBrowserFamily,
    ApplicationSessionOperatingSystemFamily,
    AuthenticatedApplicationSessionSummary,
)
from game_market_intel.storage.unit_of_work import (
    AuthenticatedPersistenceUnitOfWork,
)

type OwnSessionInventoryOutcome = Literal[
    "available",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

_SERVICE_CONFIG_ERROR = "Own session inventory service configuration is invalid."
_SERVICE_INPUT_ERROR = "Own session inventory service input is invalid."
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)
_USER_ROLES = frozenset({"user", "operator_admin"})
_CURRENT_RESULT_MATRIX: dict[str, tuple[CookieDisposition, bool]] = {
    "anonymous": ("no_cookie_action", False),
    "authenticated": ("retain_cookie", True),
    "invalid_session": ("clear_cookie", False),
    "account_unavailable": ("clear_cookie", False),
    "deletion_pending": ("clear_cookie", False),
    "service_unavailable": ("retain_cookie", False),
}
_NONAUTHENTICATED_OUTCOMES: dict[str, OwnSessionInventoryOutcome] = {
    "anonymous": "anonymous",
    "invalid_session": "invalid_session",
    "account_unavailable": "account_unavailable",
    "deletion_pending": "deletion_pending",
    "service_unavailable": "service_unavailable",
}
_INVENTORY_RESULT_MATRIX: dict[
    OwnSessionInventoryOutcome,
    tuple[CookieDisposition, bool],
] = {
    "available": ("retain_cookie", True),
    "anonymous": ("no_cookie_action", False),
    "invalid_session": ("clear_cookie", False),
    "account_unavailable": ("clear_cookie", False),
    "deletion_pending": ("clear_cookie", False),
    "service_unavailable": ("retain_cookie", False),
}


def _utc(value: object) -> datetime:
    try:
        if type(value) is not datetime or value.tzinfo is None:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if value.utcoffset() is None:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        return value.astimezone(UTC)
    except Exception:
        raise ValueError(_SERVICE_CONFIG_ERROR) from None


def _validate_chronology(
    created_at: datetime,
    last_seen_at: datetime,
    idle_expires_at: datetime,
    absolute_expires_at: datetime,
) -> None:
    if not (created_at <= last_seen_at < idle_expires_at <= absolute_expires_at):
        raise ValueError(_SERVICE_CONFIG_ERROR)


def _validate_family(
    value: object,
    allowed: frozenset[str],
) -> None:
    if value is not None and (type(value) is not str or value not in allowed):
        raise ValueError(_SERVICE_CONFIG_ERROR)


def _validate_summary_order(
    summaries: tuple[OwnApplicationSessionSummary, ...],
) -> None:
    for previous, current in zip(summaries, summaries[1:], strict=False):
        if previous.last_seen_at < current.last_seen_at:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if previous.last_seen_at != current.last_seen_at:
            continue
        if previous.created_at < current.created_at:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if previous.created_at != current.created_at:
            continue
        if previous.session_id.int > current.session_id.int:
            raise ValueError(_SERVICE_CONFIG_ERROR)


@dataclass(frozen=True, slots=True)
class OwnApplicationSessionSummary:
    session_id: UUID = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None
    is_current: bool

    def __post_init__(self) -> None:
        try:
            if type(self.session_id) is not UUID or type(self.is_current) is not bool:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            for name in (
                "created_at",
                "last_seen_at",
                "idle_expires_at",
                "absolute_expires_at",
            ):
                object.__setattr__(self, name, _utc(getattr(self, name)))
            _validate_chronology(
                self.created_at,
                self.last_seen_at,
                self.idle_expires_at,
                self.absolute_expires_at,
            )
            _validate_family(self.browser_family, _BROWSER_FAMILIES)
            _validate_family(
                self.operating_system_family,
                _OPERATING_SYSTEM_FAMILIES,
            )
        except Exception:
            raise ValueError(_SERVICE_CONFIG_ERROR) from None


@dataclass(frozen=True, slots=True)
class OwnSessionInventoryResult:
    outcome: OwnSessionInventoryOutcome
    cookie_disposition: CookieDisposition
    sessions: tuple[OwnApplicationSessionSummary, ...] = field(repr=False)

    def __post_init__(self) -> None:
        try:
            if (
                type(self.outcome) is not str
                or type(self.cookie_disposition) is not str
                or type(self.sessions) is not tuple
            ):
                raise ValueError(_SERVICE_CONFIG_ERROR)
            expected = _INVENTORY_RESULT_MATRIX.get(self.outcome)
            if expected is None or self.cookie_disposition != expected[0]:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            if not expected[1]:
                if self.sessions != ():
                    raise ValueError(_SERVICE_CONFIG_ERROR)
                return
            if not 1 <= len(self.sessions) <= 10 or any(
                type(summary) is not OwnApplicationSessionSummary
                for summary in self.sessions
            ):
                raise ValueError(_SERVICE_CONFIG_ERROR)
            identifiers = tuple(summary.session_id for summary in self.sessions)
            if len(set(identifiers)) != len(identifiers):
                raise ValueError(_SERVICE_CONFIG_ERROR)
            if sum(summary.is_current for summary in self.sessions) != 1:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            _validate_summary_order(self.sessions)
        except Exception:
            raise ValueError(_SERVICE_CONFIG_ERROR) from None


def _validate_context(
    value: object,
) -> tuple[UUID, UUID, datetime, datetime, datetime, datetime]:
    if type(value) is not SafeAuthenticatedSessionContext:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if (
        type(value.user_id) is not UUID
        or type(value.session_id) is not UUID
        or type(value.user_role) is not str
        or value.user_role not in _USER_ROLES
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    created_at = _utc(value.created_at)
    last_seen_at = _utc(value.last_seen_at)
    idle_expires_at = _utc(value.idle_expires_at)
    absolute_expires_at = _utc(value.absolute_expires_at)
    _validate_chronology(
        created_at,
        last_seen_at,
        idle_expires_at,
        absolute_expires_at,
    )
    return (
        value.user_id,
        value.session_id,
        created_at,
        last_seen_at,
        idle_expires_at,
        absolute_expires_at,
    )


def _validate_resolution(
    value: object,
) -> tuple[
    str,
    CookieDisposition,
    tuple[UUID, UUID, datetime, datetime, datetime, datetime] | None,
]:
    if type(value) is not CurrentSessionResolution:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if type(value.outcome) is not str or type(value.cookie_disposition) is not str:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    expected = _CURRENT_RESULT_MATRIX.get(value.outcome)
    if expected is None or value.cookie_disposition != expected[0]:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if expected[1]:
        return value.outcome, value.cookie_disposition, _validate_context(value.context)
    if value.context is not None:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    return value.outcome, value.cookie_disposition, None


def _validated_storage_summary(
    value: object,
    observed_at: datetime,
) -> tuple[
    UUID,
    datetime,
    datetime,
    datetime,
    datetime,
    ApplicationSessionBrowserFamily | None,
    ApplicationSessionOperatingSystemFamily | None,
]:
    if type(value) is not AuthenticatedApplicationSessionSummary:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    if type(value.session_id) is not UUID:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    created_at = _utc(value.created_at)
    last_seen_at = _utc(value.last_seen_at)
    idle_expires_at = _utc(value.idle_expires_at)
    absolute_expires_at = _utc(value.absolute_expires_at)
    _validate_chronology(
        created_at,
        last_seen_at,
        idle_expires_at,
        absolute_expires_at,
    )
    if (
        last_seen_at > observed_at
        or idle_expires_at <= observed_at
        or absolute_expires_at <= observed_at
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    _validate_family(value.browser_family, _BROWSER_FAMILIES)
    _validate_family(value.operating_system_family, _OPERATING_SYSTEM_FAMILIES)
    return (
        value.session_id,
        created_at,
        last_seen_at,
        idle_expires_at,
        absolute_expires_at,
        value.browser_family,
        value.operating_system_family,
    )


def _validate_project_and_mark_current(
    raw_summaries: object,
    *,
    observed_at: datetime,
    context: tuple[UUID, UUID, datetime, datetime, datetime, datetime],
) -> tuple[OwnApplicationSessionSummary, ...]:
    if type(raw_summaries) is not tuple or not 1 <= len(raw_summaries) <= 10:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    validated = tuple(
        _validated_storage_summary(summary, observed_at) for summary in raw_summaries
    )
    identifiers = tuple(summary[0] for summary in validated)
    if len(set(identifiers)) != len(identifiers):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    for previous, current in zip(validated, validated[1:], strict=False):
        if previous[2] < current[2]:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if previous[2] != current[2]:
            continue
        if previous[1] < current[1]:
            raise ValueError(_SERVICE_CONFIG_ERROR)
        if previous[1] != current[1]:
            continue
        if previous[0].int > current[0].int:
            raise ValueError(_SERVICE_CONFIG_ERROR)
    (
        _,
        current_session_id,
        context_created,
        context_last_seen,
        context_idle,
        context_absolute,
    ) = context
    matches = tuple(
        summary for summary in validated if summary[0] == current_session_id
    )
    if len(matches) != 1:
        raise ValueError(_SERVICE_CONFIG_ERROR)
    current = matches[0]
    if (
        current[1] != context_created
        or current[4] != context_absolute
        or not context_last_seen <= current[2] <= observed_at
        or not context_idle <= current[3] <= current[4]
    ):
        raise ValueError(_SERVICE_CONFIG_ERROR)
    return tuple(
        OwnApplicationSessionSummary(
            session_id=summary[0],
            created_at=summary[1],
            last_seen_at=summary[2],
            idle_expires_at=summary[3],
            absolute_expires_at=summary[4],
            browser_family=summary[5],
            operating_system_family=summary[6],
            is_current=summary[0] == current_session_id,
        )
        for summary in validated
    )


def _service_unavailable() -> OwnSessionInventoryResult:
    return OwnSessionInventoryResult(
        "service_unavailable",
        "retain_cookie",
        (),
    )


class OwnSessionInventoryService:
    __slots__ = (
        "_authenticated_uow_factory",
        "_clock",
        "_current_session_service",
    )

    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        authenticated_uow_factory: Callable[
            [UUID],
            AuthenticatedPersistenceUnitOfWork,
        ],
        clock: Callable[[], datetime],
    ) -> None:
        if (
            type(current_session_service) is not CurrentSessionService
            or not callable(authenticated_uow_factory)
            or not callable(clock)
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
        self._current_session_service = current_session_service
        self._authenticated_uow_factory = authenticated_uow_factory
        self._clock = clock

    def __repr__(self) -> str:
        return "OwnSessionInventoryService()"

    def list_active_sessions(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> OwnSessionInventoryResult:
        if type(correlation_id) is not UUID or (
            session_cookie is not None and type(session_cookie) is not str
        ):
            raise ValueError(_SERVICE_INPUT_ERROR)
        try:
            resolution_value = self._current_session_service.resolve(
                session_cookie,
                correlation_id=correlation_id,
            )
            outcome, cookie_disposition, context = _validate_resolution(
                resolution_value
            )
        except Exception:
            return _service_unavailable()
        if outcome != "authenticated":
            mapped_outcome = _NONAUTHENTICATED_OUTCOMES.get(outcome)
            if mapped_outcome is None:
                return _service_unavailable()
            return OwnSessionInventoryResult(
                mapped_outcome,
                cookie_disposition,
                (),
            )
        if context is None:
            return _service_unavailable()
        try:
            observed_at = _utc(self._clock())
        except Exception:
            return _service_unavailable()
        owner_user_id = context[0]
        try:
            with authorization_scope():
                assert type(resolution_value) is CurrentSessionResolution
                bind_session(resolution_value.context)
                with self._authenticated_uow_factory(owner_user_id) as uow:
                    uow_owner = uow.owner_user_id
                    if type(uow_owner) is not UUID or uow_owner != owner_user_id:
                        raise ValueError(_SERVICE_CONFIG_ERROR)
                    repository = uow.application_sessions
                    raw_summaries = repository.list_active_summaries(
                        owner_user_id,
                        observed_at=observed_at,
                    )
                    uow.rollback()
        except SessionAuthorizationRequired:
            return OwnSessionInventoryResult("invalid_session", "clear_cookie", ())
        except Exception:
            return _service_unavailable()
        try:
            sessions = _validate_project_and_mark_current(
                raw_summaries,
                observed_at=observed_at,
                context=context,
            )
            return OwnSessionInventoryResult(
                "available",
                "retain_cookie",
                sessions,
            )
        except Exception:
            return _service_unavailable()
