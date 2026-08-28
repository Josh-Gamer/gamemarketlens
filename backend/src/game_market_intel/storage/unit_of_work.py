"""Explicit transaction boundary for persistence repositories."""

from __future__ import annotations

from types import TracebackType
from typing import Literal, Protocol, Self

from game_market_intel.storage.ports import (
    AccountRepository,
    ApplicationSessionRepository,
    ExternalIdentityRepository,
    InvitationRepository,
)


class PersistenceUnitOfWork(Protocol):
    @property
    def users(self) -> AccountRepository: ...

    @property
    def external_identities(self) -> ExternalIdentityRepository: ...

    @property
    def invitations(self) -> InvitationRepository: ...

    @property
    def application_sessions(self) -> ApplicationSessionRepository: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
