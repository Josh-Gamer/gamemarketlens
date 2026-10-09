"""Short source queue transactions and explicit permit-context binding."""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic
from typing import Any, Literal, Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.durable_source_scheduler import (
    SourceTurnResult,
    TurnAction,
    current_source_turn,
)
from game_market_intel.services.source_scheduler import SourceWork


def bind_source_turn(session: Session, owner: UUID) -> None:
    request = current_source_turn(owner)
    if request is not None:
        session.execute(
            text("SELECT set_config('app.source_turn_id',:request,true)"),
            {"request": str(request)},
        )


class PostgresqlSourceQueueRepository:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def command(self, work: SourceWork, action: TurnAction) -> SourceTurnResult:
        self._active()
        if work.owner != self._owner or work.operation is None:
            raise JointStop("internal_contract")
        remaining = max(0, int((work.deadline - monotonic()) * 1000))
        maximum = 300000 if work.purpose == "prepare" else 120000
        if action in {"enter", "claim"} and remaining > maximum:
            raise JointStop("internal_contract")
        result = self._session.execute(
            text(
                "SELECT gmi.source_turn_command(:owner,:request,:operation,"
                ":provider,:purpose,:step,:action,:remaining)"
            ),
            dict(
                owner=work.owner,
                request=work.request,
                operation=work.operation,
                provider=work.provider,
                purpose=work.purpose,
                step=work.step,
                action=action,
                remaining=remaining,
            ),
        ).scalar_one()
        if (
            type(result) is not dict
            or set(result) - {"outcome", "remaining_ms"}
            or type(result.get("outcome")) is not str
            or (
                result.get("remaining_ms") is not None
                and type(result["remaining_ms"]) is not int
            )
        ):
            raise JointStop("internal_contract")
        return SourceTurnResult(result["outcome"], result.get("remaining_ms"))


class SourceQueueUnitOfWork(Protocol):
    @property
    def source_queue(self) -> PostgresqlSourceQueueRepository: ...
    def __enter__(self) -> SourceQueueUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class PostgresqlSourceQueue:
    def __init__(self, factory: Callable[[UUID], SourceQueueUnitOfWork]) -> None:
        self._factory = factory

    def command(self, work: SourceWork, action: TurnAction) -> SourceTurnResult:
        # Cleanup gets no new source authority and still uses the exact proof.
        with (
            completion_scope(action in {"finish", "cancel"}),
            self._factory(work.owner) as uow,
        ):
            result = uow.source_queue.command(work, action)
            uow.commit()
            return result
