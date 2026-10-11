"""Finite owner-notice transactions over the ordinary authenticated pool."""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.allowance_notifications import (
    AllowanceNoticeAcknowledgement,
    AllowanceNoticeCursor,
    AllowanceNoticePage,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.error_translation import (
    _sqlstate,
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)


class AllowanceNoticeAccessDenied(PersistenceError):
    message = "Allowance notice access was denied."


class PostgresqlAllowanceNotifications:
    __slots__ = ("_factory",)

    def __init__(self, factory: AuthenticatedPostgresqlSessionFactory) -> None:
        if type(factory) is not AuthenticatedPostgresqlSessionFactory:
            raise PersistenceValidationError()
        self._factory = factory

    def __repr__(self) -> str:
        return "PostgresqlAllowanceNotifications()"

    def read(self, before: AllowanceNoticeCursor | None = None) -> AllowanceNoticePage:
        if before is not None and type(before) is not AllowanceNoticeCursor:
            raise PersistenceValidationError()

        def parse(raw: object) -> AllowanceNoticePage:
            result = AllowanceNoticePage.model_validate_json(json.dumps(raw))
            if before is not None and any(
                (item.created_at, item.notification_id)
                >= (before.created_at, before.notification_id)
                for item in result.items
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_owned_allowance_notices(:owner,:stamp,:notice)",
            dict(
                stamp=before.created_at if before else None,
                notice=before.notification_id if before else None,
            ),
            parse,
        )

    def acknowledge(self, notification_id: UUID) -> AllowanceNoticeAcknowledgement:
        if type(notification_id) is not UUID or not notification_id.int:
            raise PersistenceValidationError()

        def parse(raw: object) -> AllowanceNoticeAcknowledgement:
            result = AllowanceNoticeAcknowledgement.model_validate_json(json.dumps(raw))
            if result.notification_id != notification_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.acknowledge_owned_allowance_notice(:owner,:notice)",
            dict(notice=notification_id),
            parse,
        )

    def _execute[T](
        self, query: str, parameters: dict[str, object], parse: Callable[[object], T]
    ) -> T:
        proof = current_authorization()
        if proof is None:
            raise SessionAuthorizationRequired()
        try:
            with self._factory() as session:
                with session.begin():
                    session.execute(text("SET LOCAL lock_timeout='3s'"))
                    session.execute(text("SET LOCAL statement_timeout='5s'"))
                    session.execute(
                        text("SELECT set_config('app.current_user_id',:owner,true)"),
                        dict(owner=str(proof.owner)),
                    )
                    bind_transaction_authorization(session, proof.owner)
                    raw = session.scalar(
                        text(query), {**parameters, "owner": proof.owner}
                    )
                    try:
                        result = parse(raw)
                    except (TypeError, ValueError):
                        raise PersistenceOperationError() from None
                return result
        except SQLAlchemyError as error:
            if _sqlstate(error) == "42501":
                raise AllowanceNoticeAccessDenied() from None
            raise translate_postgresql_error(error) from None
