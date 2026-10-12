"""Typed notification calls using the existing finite, session-bound transport."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Protocol

from game_market_intel.administration_attention import AttentionSummary
from game_market_intel.administration_incidents import IncidentQuery
from game_market_intel.administration_notification_views import (
    NotificationObservation,
    NotificationPage,
)
from game_market_intel.administration_notifications import (
    ApplyNotificationBatch,
    NotificationBatchQuery,
    NotificationBatchStatus,
    PrepareNotificationBatch,
)
from game_market_intel.administration_operation_state import IncidentStateQuery
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceValidationError,
)


class NotificationExecutor(Protocol):
    def __call__[T](
        self, query: str, parameters: dict[str, object], parse: Callable[[object], T]
    ) -> T: ...


class PostgresqlAdministrationNotifications:
    """No pool, session, grant or caller identity is created by this adapter."""

    __slots__ = ("_execute",)

    def __init__(self, execute: NotificationExecutor) -> None:
        self._execute = execute

    def read_page(self, query: IncidentQuery) -> NotificationPage:
        if type(query) is not IncidentQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> NotificationPage:
            result = NotificationPage.model_validate_json(json.dumps(value))
            if query.cursor is not None and any(
                (item.first_recorded_at, item.incident_id)
                >= (query.cursor.first_recorded_at, query.cursor.incident_id)
                for item in result.page.items
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_notifications(:owner,:time,:incident)",
            dict(
                time=None if query.cursor is None else query.cursor.first_recorded_at,
                incident=None if query.cursor is None else query.cursor.incident_id,
            ),
            parse,
        )

    def read_summary(self) -> AttentionSummary:
        return self._execute(
            "SELECT gmi.read_administration_notification_summary(:owner)",
            {},
            lambda value: AttentionSummary.model_validate_json(json.dumps(value)),
        )

    def read_state(self, query: IncidentStateQuery) -> NotificationObservation:
        if type(query) is not IncidentStateQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> NotificationObservation:
            result = NotificationObservation.model_validate_json(json.dumps(value))
            if result.state.incident_id != query.incident_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_notification_state(:owner,:incident)",
            dict(incident=query.incident_id),
            parse,
        )

    def prepare(self, request: PrepareNotificationBatch) -> NotificationBatchStatus:
        if type(request) is not PrepareNotificationBatch:
            raise PersistenceValidationError()

        def parse(value: object) -> NotificationBatchStatus:
            result = NotificationBatchStatus.model_validate_json(json.dumps(value))
            if (
                result.snapshot.snapshot_id != request.request_id
                or result.snapshot.scope != request.scope
                or (
                    request.scope == "page"
                    and result.snapshot.item_count != len(request.items)
                )
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.prepare_administration_notification_batch"
            "(:owner,:request,:scope,CAST(:items AS jsonb))",
            dict(
                request=request.request_id,
                scope=request.scope,
                items=json.dumps(
                    [item.model_dump(mode="json") for item in request.items]
                ),
            ),
            parse,
        )

    def read_batch(self, query: NotificationBatchQuery) -> NotificationBatchStatus:
        if type(query) is not NotificationBatchQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> NotificationBatchStatus:
            result = NotificationBatchStatus.model_validate_json(json.dumps(value))
            if result.snapshot.snapshot_id != query.snapshot_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_notification_batch(:owner,:snapshot)",
            dict(snapshot=query.snapshot_id),
            parse,
        )

    def apply(self, request: ApplyNotificationBatch) -> NotificationBatchStatus:
        if type(request) is not ApplyNotificationBatch:
            raise PersistenceValidationError()

        def parse(value: object) -> NotificationBatchStatus:
            result = NotificationBatchStatus.model_validate_json(json.dumps(value))
            if (
                result.snapshot.snapshot_id != request.snapshot_id
                or result.state != "applied"
                or result.receipt is None
                or result.receipt.request_id != request.request_id
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.apply_administration_notification_batch"
            "(:owner,:snapshot,:request)",
            dict(snapshot=request.snapshot_id, request=request.request_id),
            parse,
        )
