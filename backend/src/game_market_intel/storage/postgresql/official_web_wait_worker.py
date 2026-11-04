"""Short transactions for committed delayed-log claims, never product execution.

The composition owner must supply the exact successor catalog admission. This
store is not wired into the application until that catalog and native proof exist.
No HTTP request or secret is owned here; uncertain commits are never retried.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from time import monotonic
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)


def _bytes(value: object) -> bytes:
    if isinstance(value, memoryview):
        value = bytes(value)
    if type(value) is not bytes or not 1 <= len(value) <= 600_000:
        raise PersistenceValidationError()
    return value


class PostgresqlOfficialWebWaitStore:
    def __init__(
        self,
        engine: Engine,
        *,
        admit_catalog: Callable[[Connection], None],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self._engine, self._admit = engine, admit_catalog
        self._clock, self._on_change = clock, on_change

    def __repr__(self) -> str:
        return "PostgresqlOfficialWebWaitStore()"

    @contextmanager
    def _transaction(self, owner: UUID | None = None) -> Iterator[Connection]:
        try:
            with self._engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout='250ms'"))
                connection.execute(text("SET LOCAL statement_timeout='2s'"))
                self._admit(connection)
                if owner is not None:
                    connection.execute(
                        text("SELECT set_config('app.current_user_id',:owner,true)"),
                        {"owner": str(owner)},
                    )
                yield connection
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        except (ValueError, TypeError, KeyError):
            raise PersistenceValidationError() from None

    @staticmethod
    def _now(connection: Connection) -> datetime:
        value = connection.scalar(text("SELECT clock_timestamp()"))
        if type(value) is not datetime:
            raise PersistenceValidationError()
        return utc(value)

    def claim(self, worker: UUID) -> WebAccountingClaim | None:
        if type(worker) is not UUID or not worker.int:
            raise PersistenceValidationError()
        with self._transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.claim_official_web_accounting_lookup(:worker)"),
                {"worker": worker},
            )
            result = None
            if value is not None:
                result = WebAccountingClaim.model_validate_json(_bytes(value))
                result.require_live(worker, now=self._now(connection))
        # A valid SQL result is not authority until its commit acknowledges.
        if result is not None:
            result.require_live(worker, now=self._clock())
        return result

    def check(self, claim: WebAccountingClaim) -> None:
        claim.require_live(claim.lookup.worker_id, now=self._clock())
        with self._transaction(claim.wait.owner_user_id) as connection:
            value = connection.scalar(
                text(
                    "SELECT gmi.check_official_web_accounting_lookup("
                    ":owner,:lookup,:worker)"
                ),
                self._identity(claim),
            )
            if value is not True:
                raise PersistenceValidationError()
        claim.require_live(claim.lookup.worker_id, now=self._clock())

    @staticmethod
    def _identity(claim: WebAccountingClaim) -> dict[str, UUID]:
        return dict(
            owner=claim.wait.owner_user_id,
            lookup=claim.lookup.lookup_id,
            worker=claim.lookup.worker_id,
        )

    def source_command(
        self,
        claim: WebAccountingClaim,
        work: SourceWork,
        action: Literal["enter", "claim", "dispatch", "finish", "cancel"],
    ) -> SourceTurnResult:
        work.validate()
        if (
            work.owner != claim.wait.owner_user_id
            or work.request != claim.lookup.lookup_id
            or work.operation != claim.lookup.lookup_id
            or work.provider != "tavily"
            or work.purpose != "report"
            or work.step != "official-web-logs"
            or work.service_seconds != 10.0
            or action not in {"enter", "claim", "dispatch", "finish", "cancel"}
        ):
            raise PersistenceValidationError()
        remaining = max(0, int((work.deadline - monotonic()) * 1000))
        if action in {"enter", "claim", "dispatch"}:
            claim.require_live(claim.lookup.worker_id, now=self._clock())
            if not 0 < remaining <= 120_000:
                raise PersistenceValidationError()
        with self._transaction(claim.wait.owner_user_id) as connection:
            result = connection.scalar(
                text(
                    "SELECT gmi.official_web_wait_source_command("
                    ":owner,:lookup,:worker,:action,:remaining)"
                ),
                self._identity(claim) | dict(action=action, remaining=remaining),
            )
            if (
                type(result) is not dict
                or set(result) - {"outcome", "remaining_ms"}
                or type(result.get("outcome")) is not str
                or (
                    result.get("remaining_ms") is not None
                    and type(result["remaining_ms"]) is not int
                )
                or (action == "dispatch" and result != {"outcome": "authorized"})
            ):
                raise PersistenceValidationError()
            outcome = SourceTurnResult(result["outcome"], result.get("remaining_ms"))
        if action in {"enter", "claim", "dispatch"}:
            claim.require_live(claim.lookup.worker_id, now=self._clock())
        return outcome

    def finish(
        self,
        claim: WebAccountingClaim,
        outcome: Literal["missing", "matched", "unavailable"],
        *,
        response_sha256: str | None = None,
        matched: tuple[UUID, ...] = (),
    ) -> OfficialWebAccountingWait:
        if outcome not in {"missing", "matched", "unavailable"}:
            raise PersistenceValidationError()
        with self._transaction(claim.wait.owner_user_id) as connection:
            value = connection.scalar(
                text(
                    "SELECT gmi.finish_official_web_accounting_lookup("
                    ":owner,:lookup,:worker,:outcome,:response,:matched)"
                ),
                self._identity(claim)
                | dict(
                    outcome=outcome, response=response_sha256, matched=list(matched)
                ),
            )
            result = OfficialWebAccountingWait.model_validate_json(_bytes(value))
            result.require_continuation(claim.wait)
            if len(result.lookups) != len(claim.wait.lookups):
                raise PersistenceValidationError()
            last = result.lookups[-1]
            if (
                last.finished_at is None
                or last.outcome != outcome
                or last.log_response_sha256 != response_sha256
                or last.matched_operations != matched
            ):
                raise PersistenceValidationError()
        return result

    def reconcile(self) -> int:
        with self._transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.reconcile_official_web_accounting_waits()")
            )
            if type(value) is not int or not 0 <= value <= 100:
                raise PersistenceValidationError()
        if value and self._on_change is not None:
            self._on_change()
        return value

    def next_lookup_at(self) -> datetime | None:
        with self._transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.next_official_web_accounting_lookup()")
            )
            result: datetime | None = None
            if value is not None:
                if type(value) is not datetime:
                    raise PersistenceValidationError()
                result = utc(value)
        return result
