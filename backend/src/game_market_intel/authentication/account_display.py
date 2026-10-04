"""Verified current-owner email for the private same-origin account display."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
)
from game_market_intel.storage.account_records import ExternalIdentityRecord
from game_market_intel.storage.unit_of_work import AuthenticatedPersistenceUnitOfWork


def current_account_email(
    context: SafeAuthenticatedSessionContext,
    *,
    factory: Callable[[UUID], AuthenticatedPersistenceUnitOfWork],
    observed_at: datetime,
) -> str | None:
    """Read after transaction authorization; never guess an ambiguous binding."""
    if type(context) is not SafeAuthenticatedSessionContext:
        raise SessionAuthorizationRequired()
    with authorization_scope():
        bind_session(context)
        with factory(context.user_id) as uow:
            if uow.owner_user_id != context.user_id:
                raise SessionAuthorizationRequired()
            # This protected read rechecks the credential/password/session boundary
            # in the same transaction before any private identity data is read.
            sessions = uow.application_sessions.list_active_summaries(
                context.user_id, observed_at=observed_at
            )
            if not any(item.session_id == context.session_id for item in sessions):
                raise SessionAuthorizationRequired()
            identities = uow.external_identities.list_for_user(context.user_id, limit=2)
            if any(
                type(item) is not ExternalIdentityRecord
                or item.user_id != context.user_id
                for item in identities
            ):
                raise SessionAuthorizationRequired()
            email = None
            if len(identities) == 1:
                identity = identities[0]
                if (
                    identity.email_verified is True
                    and identity.normalized_email is not None
                ):
                    email = NormalizedVerifiedEmail(
                        identity.normalized_email
                    ).normalized_email
            uow.rollback()
    return email
