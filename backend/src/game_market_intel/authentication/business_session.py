"""Request-local frozen server proof; no wire input or replacement session lookup."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.report_history_records import (
    AutomaticReportOwnerUnavailableError,
)


class SessionAuthorizationRequired(
    AutomaticReportOwnerUnavailableError, ResearchCostUnavailable
):
    """Definite authorization refusal, before a provider dispatch commit."""

    message = "Session authentication required."

    def __init__(self) -> None:
        # Both public owner APIs recognize this refusal. Their base constructors
        # have different signatures, so initialize the common exception directly.
        RuntimeError.__init__(self, self.message)


@dataclass(frozen=True, slots=True, repr=False)
class BusinessSessionAuthorization:
    owner: UUID
    session: UUID
    credential_digest: bytes
    deadline: datetime
    policy_version: str = "r5-fresh-auth-300-v1"

    def __post_init__(self) -> None:
        if (
            type(self.owner) is not UUID
            or type(self.session) is not UUID
            or type(self.credential_digest) is not bytes
            or len(self.credential_digest) != 32
            or type(self.deadline) is not datetime
            or self.deadline.tzinfo is None
            or self.policy_version != "r5-fresh-auth-300-v1"
        ):
            raise ValueError("Session authorization unavailable.")


_AUTHORIZATION: ContextVar[BusinessSessionAuthorization | None] = ContextVar(
    "gmi_business_session_authorization", default=None
)


def current_authorization() -> BusinessSessionAuthorization | None:
    return _AUTHORIZATION.get()


def install_authorization(
    value: BusinessSessionAuthorization | None,
) -> Token[BusinessSessionAuthorization | None]:
    return _AUTHORIZATION.set(value)


def reset_authorization(token: Token[BusinessSessionAuthorization | None]) -> None:
    """Restore the caller's authorization scope."""
    _AUTHORIZATION.reset(token)


def bind_session(context: object) -> None:
    from game_market_intel.authentication.current_session import (
        SafeAuthenticatedSessionContext,
    )

    if type(context) is not SafeAuthenticatedSessionContext:
        raise SessionAuthorizationRequired()
    proof = None
    if context.credential_digest is not None:
        proof = BusinessSessionAuthorization(
            context.user_id,
            context.session_id,
            context.credential_digest,
            context.absolute_expires_at,
        )
    install_authorization(proof)


@contextmanager
def authorization_scope(
    value: BusinessSessionAuthorization | None = None,
) -> Iterator[None]:
    token = install_authorization(value)
    try:
        yield
    finally:
        reset_authorization(token)
