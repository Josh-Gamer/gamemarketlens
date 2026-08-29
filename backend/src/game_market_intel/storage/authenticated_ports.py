"""Restricted provider-neutral repository protocols for authenticated requests."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    SafeClientMetadata,
    UserRecord,
)


class AuthenticatedAccountRepository(Protocol):
    def get(self, user_id: UUID) -> UserRecord | None: ...


class AuthenticatedExternalIdentityRepository(Protocol):
    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ExternalIdentityRecord, ...]: ...

    def update_observation(
        self,
        external_identity_id: UUID,
        *,
        user_id: UUID,
        normalized_email: str | None,
        email_verified: bool,
        last_seen_at: datetime,
    ) -> ExternalIdentityRecord: ...


class AuthenticatedApplicationSessionRepository(Protocol):
    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int,
    ) -> tuple[ApplicationSessionRecord, ...]: ...

    def rotate(
        self,
        session_id: UUID,
        *,
        user_id: UUID,
        expected_rotation_counter: int,
        new_session_token_hash: bytes,
        last_seen_at: datetime,
        idle_expires_at: datetime,
        safe_client_metadata: SafeClientMetadata,
    ) -> ApplicationSessionRecord: ...

    def revoke(
        self,
        session_id: UUID,
        *,
        user_id: UUID,
        revoked_at: datetime,
        revocation_reason: str | None,
    ) -> ApplicationSessionRecord: ...
