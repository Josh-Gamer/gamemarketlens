"""Short durable queue transactions; waiting holds no connection or money."""

from __future__ import annotations

import logging
from collections.abc import Callable
from time import monotonic, sleep
from typing import Any, Literal, Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.execution_wait_budget import (
    QUEUE_POLL_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)


class PostgresqlModelQueueRepository:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def command(self, kind: ExecutionKind, operation: UUID, action: str) -> str:
        self._active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        value = self._session.execute(
            text("SELECT gmi.model_queue_command(:owner,:kind,:operation,:action)"),
            dict(owner=self._owner, kind=kind, operation=operation, action=action),
        ).scalar_one()
        if type(value) is not str:
            raise ResearchCostUnavailable()
        return value


class QueueUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def model_queue(self) -> PostgresqlModelQueueRepository: ...
    def __enter__(self) -> QueueUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class PostgresqlModelQueue:
    def __init__(
        self,
        factory: Callable[[UUID], QueueUnitOfWork],
        *,
        clock: Callable[[], float] = monotonic,
        wait: Callable[[float], None] = sleep,
        on_change: Callable[[], None] = lambda: None,
    ) -> None:
        self._factory, self._clock, self._wait = factory, clock, wait
        self._on_change = on_change

    def _command(
        self, owner: UUID, kind: ExecutionKind, operation: UUID, action: str
    ) -> str:
        with self._factory(owner) as uow:
            product = current_product_execution(owner)
            uow.daily_products.lock_execution(required=product is not None)
            result = uow.model_queue.command(kind, operation, action)
            if (
                product is not None
                and action in {"enter", "claim"}
                and result in {"ready", "waiting"}
            ):
                if kind == "news":
                    # Enter and claim already verified the bound operation,
                    # live worker and saved evidence in the queue command.
                    uow.daily_products.validate_news_execution_budget(product)
                else:
                    uow.daily_products.operation(product, kind, operation)
            uow.commit()
        if action in {"enter", "cancel"}:
            try:
                self._on_change()
            except Exception:
                logging.getLogger(__name__).warning(
                    "Model recovery queue wakeup failed."
                )
        return result

    def acquire(
        self,
        owner: UUID,
        kind: ExecutionKind,
        operation: UUID,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> None:
        started = self._clock()
        try:
            for attempt in range(QUEUE_WAIT_SECONDS // QUEUE_POLL_SECONDS + 1):
                if cancelled() or self._clock() - started >= QUEUE_WAIT_SECONDS:
                    raise ModelQueueUnavailable("queue_expired")
                result = self._command(
                    owner, kind, operation, "enter" if attempt == 0 else "claim"
                )
                if result == "ready":
                    if cancelled() or self._clock() - started >= QUEUE_WAIT_SECONDS:
                        raise ModelQueueUnavailable("queue_expired")
                    return
                if result == "authentication_required":
                    raise SessionAuthorizationRequired()
                failures = {
                    "owner_risk_pending": ResearchCostUnavailable("owner_risk_pending"),
                    "risk_capacity": ResearchCostUnavailable("risk_capacity"),
                    "owner_risk_cooldown": ResearchCostUnavailable(
                        "owner_risk_cooldown"
                    ),
                    "owner_risk_rate_limit": ResearchCostUnavailable(
                        "owner_risk_rate_limit"
                    ),
                    "risk_cooldown": ResearchCostUnavailable("risk_cooldown"),
                    "risk_budget": ResearchCostUnavailable("risk_budget"),
                    "disabled": ResearchCostUnavailable("disabled"),
                    "busy": ResearchCostUnavailable("busy"),
                    "queue_full": ModelQueueUnavailable("queue_full"),
                    "queue_duplicate": ModelQueueUnavailable("queue_duplicate"),
                    "queue_expired": ModelQueueUnavailable("queue_expired"),
                }
                if result in failures:
                    raise failures[result]
                if result != "waiting":
                    raise ResearchCostUnavailable()
                remaining = QUEUE_WAIT_SECONDS - (self._clock() - started)
                if remaining <= 0:
                    raise ModelQueueUnavailable("queue_expired")
                self._wait(min(QUEUE_POLL_SECONDS, remaining))
            raise ModelQueueUnavailable("queue_expired")
        except BaseException as error:
            if not (
                isinstance(error, ModelQueueUnavailable)
                and error.reason == "queue_duplicate"
            ):
                self.cancel(owner, kind, operation)
            raise

    def cancel(self, owner: UUID, kind: ExecutionKind, operation: UUID) -> None:
        try:
            self._command(owner, kind, operation, "cancel")
        except Exception:
            # No dispatch follows. Durable expiry owns an unconfirmed cancellation.
            pass
