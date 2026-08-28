"""Provider-neutral repository protocols for account persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Final, Protocol
from uuid import UUID

from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    InvitationRecord,
    SafeClientMetadata,
    UserRecord,
    UserRole,
    UserStatus,
)

MAX_EXTERNAL_IDENTITIES_PER_READ: Final = 16
MAX_APPLICATION_SESSIONS_PER_READ: Final = 100


class AccountRepository(Protocol):
    def add(self, record: UserRecord) -> None: ...

    def get(self, user_id: UUID) -> UserRecord | None: ...

    def update_lifecycle(
        self,
        user_id: UUID,
        *,
        role: UserRole,
        status: UserStatus,
        updated_at: datetime,
        deleted_at: datetime | None,
    ) -> UserRecord: ...


class ExternalIdentityRepository(Protocol):
    def add(self, record: ExternalIdentityRecord) -> None: ...

    def get_by_issuer_subject(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityRecord | None: ...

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


class InvitationRepository(Protocol):
    def add(self, record: InvitationRecord) -> None: ...

    def get_by_token_hash(self, token_hash: bytes) -> InvitationRecord | None: ...

    def consume(
        self,
        invitation_id: UUID,
        *,
        consumed_by_user_id: UUID,
        consumed_at: datetime,
    ) -> InvitationRecord: ...

    def revoke(
        self,
        invitation_id: UUID,
        *,
        revoked_at: datetime,
    ) -> InvitationRecord: ...


class ApplicationSessionRepository(Protocol):
    def add(self, record: ApplicationSessionRecord) -> None: ...

    def get_by_token_hash(
        self,
        session_token_hash: bytes,
    ) -> ApplicationSessionRecord | None: ...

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
