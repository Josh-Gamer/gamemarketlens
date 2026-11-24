"""Finite R5 policies and pure deadline rules; never selects a stored row's policy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

V1 = "r5-fresh-auth-300-v1"
V2 = "r5-research-idle1800-absolute14400-v2"
V3 = "r5-research-idle3600-absolute14400-v3"
V4 = "r5-device-absolute604800-v4"
DEFAULT_POLICIES = frozenset((V1, V2, V3))
RESEARCH_POLICIES = frozenset((V2, V3, V4))
POLICIES = DEFAULT_POLICIES | {V4}
DEVICE_LOGIN_SECONDS = 7 * 24 * 60 * 60
IDLE_SECONDS = 1800
ABSOLUTE_SECONDS = 14400
RECENT_AUTH_SECONDS = 300


def idle_seconds(policy: str) -> int:
    """Preserve each stored research policy; never reinterpret a predecessor."""
    if policy == V2:
        return IDLE_SECONDS
    if policy == V3:
        return 3600
    if policy == V4:
        return DEVICE_LOGIN_SECONDS
    raise ValueError("Session policy is invalid.")


def utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Session time is invalid.")
    return value.astimezone(UTC)


def issuance_deadlines(
    policy: str, issued_at: datetime, auth_time: int
) -> tuple[datetime, datetime]:
    issued_at = utc(issued_at)
    if type(auth_time) is not int or not 0 <= auth_time <= 253402300799:
        raise ValueError("Authentication time is invalid.")
    authenticated_at = datetime.fromtimestamp(auth_time, UTC)
    if authenticated_at > issued_at + timedelta(seconds=60):
        raise ValueError("Authentication time is invalid.")
    if policy == V1:
        deadline = min(
            issued_at + timedelta(days=30),
            authenticated_at + timedelta(seconds=RECENT_AUTH_SECONDS),
        )
        idle = min(issued_at + timedelta(hours=12), deadline)
    elif policy in RESEARCH_POLICIES:
        lifetime = timedelta(
            seconds=DEVICE_LOGIN_SECONDS if policy == V4 else ABSOLUTE_SECONDS
        )
        deadline = min(issued_at, authenticated_at) + lifetime
        idle = min(issued_at + timedelta(seconds=idle_seconds(policy)), deadline)
    else:
        raise ValueError("Session policy is invalid.")
    if issued_at >= idle:
        raise ValueError("Session authentication required.")
    return idle, deadline


def admitted_idle(
    *, idle: datetime, deadline: datetime, activity_at: datetime, policy: str = V2
) -> datetime:
    """Called only for admitted business activity, using the post-lock DB time."""
    idle, deadline, activity_at = map(utc, (idle, deadline, activity_at))
    if idle > deadline or activity_at >= idle or activity_at >= deadline:
        raise ValueError("Session authentication required.")
    return min(
        max(idle, activity_at + timedelta(seconds=idle_seconds(policy))), deadline
    )


def recently_authenticated(auth_time: int, now: datetime) -> bool:
    if type(auth_time) is not int or not 0 <= auth_time <= 253402300799:
        return False
    age = utc(now).timestamp() - auth_time
    # Accepted issuance clock skew never creates additional recent-auth time.
    return 0 <= age < RECENT_AUTH_SECONDS
