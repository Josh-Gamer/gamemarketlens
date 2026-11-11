"""Short committed delayed-lookup transactions; no old product worker context.

Only exact SC49/SC50 catalogs are admitted. Claims leave after commit acknowledgement;
failures never retry or grant I/O authority. Fee completion uses a separate facade.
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

from game_market_intel.daily_product_usage import require_utc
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
from game_market_intel.storage.postgresql.official_web_collection_schema import (
    MAX_RECORD_BYTES,
)
from game_market_intel.storage.postgresql.wait_verification_catalog import (
    admit_supported_web_wait_catalog,
)


class PostgresqlOfficialWebWaitStore:
    def __init__(
        self,
        engine: Engine,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self._engine, self._clock, self._changed = engine, clock, on_change

    def __repr__(self) -> str:
        return "PostgresqlOfficialWebWaitStore()"

    @contextmanager
    def transaction(self, owner: UUID | None = None) -> Iterator[Connection]:
        try:
            if owner is not None and (type(owner) is not UUID or not owner.int):
                raise ValueError("Lookup owner unavailable.")
            with self._engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout='1s'"))
                connection.execute(text("SET LOCAL statement_timeout='5s'"))
                admit_supported_web_wait_catalog(connection)
                if owner is not None:
                    connection.execute(
                        text("SELECT set_config('app.current_user_id',:owner,true)"),
                        dict(owner=str(owner)),
                    )
                # No credential, session, model or original worker is installed.
                yield connection
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        except (TypeError, ValueError, KeyError):
            raise PersistenceValidationError() from None

    @staticmethod
    def content(value: object, maximum: int) -> bytes:
        if not isinstance(value, (bytes, memoryview)) or not 0 < len(value) <= maximum:
            raise PersistenceValidationError()
        return bytes(value)

    def claim(self, worker: UUID) -> WebAccountingClaim | None:
        if type(worker) is not UUID or not worker.int:
            raise PersistenceValidationError()
        with self.transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.claim_official_web_accounting_lookup(:worker)"),
                dict(worker=worker),
            )
            claim = None
            if value is not None:
                claim = WebAccountingClaim.model_validate_json(
                    self.content(value, 2 * MAX_RECORD_BYTES + 16384)
                )
                stamp = connection.scalar(text("SELECT clock_timestamp()"))
                if type(stamp) is not datetime:
                    raise PersistenceValidationError()
                claim.require_live(worker, now=stamp)
        if claim is not None:
            claim.require_live(worker, now=self._clock())
        return claim

    def reconcile(self) -> int:
        with self.transaction() as connection:
            changed = connection.scalar(
                text("SELECT gmi.reconcile_official_web_accounting_waits()")
            )
            if type(changed) is not int or not 0 <= changed <= 100:
                raise PersistenceValidationError()
        if changed and self._changed is not None:
            self._changed()
        return changed

    def next_lookup_at(self) -> datetime | None:
        with self.transaction() as connection:
            due: datetime | None = connection.scalar(
                text("SELECT gmi.next_official_web_accounting_lookup()")
            )
            if due is not None:
                if type(due) is not datetime:
                    raise PersistenceValidationError()
                require_utc(due)
        return due

    def check(self, claim: WebAccountingClaim) -> None:
        claim.require_live(claim.lookup.worker_id, now=self._clock())
        with self.transaction(claim.wait.owner_user_id) as connection:
            if (
                connection.scalar(
                    text("SELECT gmi.check_official_web_accounting_lookup(:o,:l,:w)"),
                    dict(
                        o=claim.wait.owner_user_id,
                        l=claim.lookup.lookup_id,
                        w=claim.lookup.worker_id,
                    ),
                )
                is not True
            ):
                raise PersistenceValidationError()

    def source_command(
        self,
        claim: WebAccountingClaim,
        work: SourceWork,
        action: Literal["enter", "claim", "dispatch", "finish", "cancel"],
    ) -> SourceTurnResult:
        work.validate()
        if (
            action not in {"enter", "claim", "dispatch", "finish", "cancel"}
            or work.owner != claim.wait.owner_user_id
            or work.request != claim.lookup.lookup_id
            or work.operation != work.request
            or (work.provider, work.purpose, work.step, work.service_seconds)
            != ("tavily", "report", "official-web-logs", 10)
        ):
            raise PersistenceValidationError()
        remaining = max(0, int((work.deadline - monotonic()) * 1000))
        if action in {"enter", "claim", "dispatch"}:
            claim.require_live(claim.lookup.worker_id, now=self._clock())
            if not 0 < remaining <= 120000:
                raise PersistenceValidationError()
        with self.transaction(work.owner) as connection:
            value = connection.scalar(
                text("SELECT gmi.official_web_wait_source_command(:o,:l,:w,:a,:ms)"),
                dict(
                    o=work.owner,
                    l=work.request,
                    w=claim.lookup.worker_id,
                    a=action,
                    ms=remaining,
                ),
            )
            if (
                type(value) is not dict
                or set(value) - {"outcome", "remaining_ms"}
                or type(value.get("outcome")) is not str
                or (
                    value.get("remaining_ms") is not None
                    and type(value["remaining_ms"]) is not int
                )
            ):
                raise PersistenceValidationError()
            result = SourceTurnResult(value["outcome"], value.get("remaining_ms"))
        return result

    def finish(
        self,
        claim: WebAccountingClaim,
        outcome: Literal["missing", "matched", "unavailable"],
        *,
        response_sha256: str | None = None,
        matched: tuple[UUID, ...] = (),
    ) -> OfficialWebAccountingWait:
        with self.transaction(claim.wait.owner_user_id) as connection:
            value = connection.scalar(
                text(
                    "SELECT gmi.finish_official_web_accounting_lookup("
                    ":o,:l,:w,:s,:r,:m)"
                ),
                dict(
                    o=claim.wait.owner_user_id,
                    l=claim.lookup.lookup_id,
                    w=claim.lookup.worker_id,
                    s=outcome,
                    r=response_sha256,
                    m=list(matched),
                ),
            )
            result = OfficialWebAccountingWait.model_validate_json(
                self.content(value, 16384)
            )
            result.require_continuation(claim.wait)
            if (
                len(result.lookups) != len(claim.wait.lookups)
                or result.closed_at is not None
                or result.lookups[-1].outcome != outcome
                or result.lookups[-1].log_response_sha256 != response_sha256
                or result.lookups[-1].matched_operations != matched
            ):
                raise PersistenceValidationError()
        return result
